#!/usr/bin/env python3
"""On-demand PipeWire/libcamera -> v4l2loopback relay for V4L2-only apps (e.g. Webex).

Holds the v4l2loopback output fd open so the device stays visible as a V4L2 capture
camera even with exclusive_caps=1, while only activating the PipeWire/libcamera
stream when a consumer actually starts capturing (V4L2_EVENT_PRI_CLIENT_USAGE).
"""

import fcntl
import logging
import os
import signal
import struct
import sys

import gi

gi.require_version("Gst", "1.0")
from gi.repository import GLib, Gst  # noqa: E402

try:
    from gi.repository import GLibUnix
except ImportError:
    GLibUnix = None

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    stream=sys.stderr,
)
log = logging.getLogger("ipu6-v4l2-relay")

DEVICE = os.environ.get("V4L2_RELAY_DEVICE", "/dev/video0")
TARGET = os.environ.get("V4L2_RELAY_TARGET", "libcamera_input.__SB_.PC00.LNK1")
WIDTH = int(os.environ.get("V4L2_RELAY_WIDTH", "1280"))
HEIGHT = int(os.environ.get("V4L2_RELAY_HEIGHT", "720"))
FPS = int(os.environ.get("V4L2_RELAY_FPS", "30"))
STOP_GRACE_MS = int(os.environ.get("V4L2_RELAY_STOP_GRACE_MS", "1500"))
DENOISE = float(os.environ.get("V4L2_RELAY_DENOISE", "56"))
SHARPEN = os.environ.get("V4L2_RELAY_SHARPEN")

VIDIOC_S_FMT = 0xC0D05605
VIDIOC_S_PARM = 0xC0CC5616
VIDIOC_SUBSCRIBE_EVENT = 0x4020565A
VIDIOC_DQEVENT = 0x80885659

V4L2_BUF_TYPE_VIDEO_OUTPUT = 2
V4L2_PIX_FMT_YUYV = int.from_bytes(b"YUYV", "little")
V4L2_EVENT_PRI_CLIENT_USAGE = 0x10E00001  # v4l2loopback >= 0.13

BLACK_FRAME = b"\x10\x80" * (WIDTH * HEIGHT)


class Relay:
    def __init__(self) -> None:
        self.fd = self._open_and_init_loopback()
        self.pipeline = None
        self._using_vaapi = False
        self.client_count = 0
        self.stop_timer_id = None
        self.loop = GLib.MainLoop()

    def _open_and_init_loopback(self) -> int:
        fd = os.open(DEVICE, os.O_RDWR | os.O_NONBLOCK | os.O_CLOEXEC)

        # Subscribe to v4l2loopback client usage events
        sub = struct.pack("<III20x", V4L2_EVENT_PRI_CLIENT_USAGE, 0, 0)
        fcntl.ioctl(fd, VIDIOC_SUBSCRIBE_EVENT, sub)

        # Configure OUTPUT format (1280x720 YUYV)
        fmt = bytearray(208)
        struct.pack_into("<I", fmt, 0, V4L2_BUF_TYPE_VIDEO_OUTPUT)
        struct.pack_into(
            "<IIIIIII",
            fmt,
            8,
            WIDTH,
            HEIGHT,
            V4L2_PIX_FMT_YUYV,
            1,  # V4L2_FIELD_NONE
            WIDTH * 2,
            WIDTH * HEIGHT * 2,
            0,
        )
        fcntl.ioctl(fd, VIDIOC_S_FMT, fmt)

        # Configure nominal framerate
        parm = bytearray(204)
        struct.pack_into("<I", parm, 0, V4L2_BUF_TYPE_VIDEO_OUTPUT)
        struct.pack_into("<IIII", parm, 4, 0, 0, 1, FPS)
        fcntl.ioctl(fd, VIDIOC_S_PARM, parm)

        # Prime with one black frame so exclusive_caps=1 exposes CAPTURE
        os.write(fd, BLACK_FRAME)
        log.info(
            "Initialized %s (%dx%d YUYV @ %dfps), target=%s",
            DEVICE,
            WIDTH,
            HEIGHT,
            FPS,
            TARGET,
        )
        return fd

    def _on_new_sample(self, sink):
        sample = sink.emit("pull-sample")
        if sample is None:
            return Gst.FlowReturn.OK
        buf = sample.get_buffer()
        ok, mapinfo = buf.map(Gst.MapFlags.READ)
        if ok:
            try:
                os.write(self.fd, mapinfo.data)
            except OSError as exc:
                log.warning("Write to %s failed: %s", DEVICE, exc)
            finally:
                buf.unmap(mapinfo)
        return Gst.FlowReturn.OK

    def _build_pipeline_desc(self, use_vaapi: bool) -> str:
        if use_vaapi and DENOISE > 0 and Gst.ElementFactory.find("vapostproc") is not None:
            va_opts = f"denoise={DENOISE:g}"
            if SHARPEN is not None and SHARPEN != "":
                va_opts += f" sharpen={float(SHARPEN):g}"
            # Intel iHD hardware denoise requires NV12 input (silently ignored on RGB),
            # so convert RGBA -> NV12 in VAMemory first, then denoise -> YUY2.
            return (
                f"pipewiresrc target-object={TARGET} do-timestamp=true ! "
                f"vapostproc ! video/x-raw(memory:VAMemory),format=NV12,width={WIDTH},height={HEIGHT} ! "
                f"vapostproc {va_opts} ! "
                f"video/x-raw,format=YUY2,width={WIDTH},height={HEIGHT} ! "
                f"appsink name=sink emit-signals=true max-buffers=2 drop=true sync=false"
            )
        return (
            f"pipewiresrc target-object={TARGET} do-timestamp=true ! "
            f"videoconvert ! videoscale ! "
            f"video/x-raw,format=YUY2,width={WIDTH},height={HEIGHT} ! "
            f"appsink name=sink emit-signals=true max-buffers=2 drop=true sync=false"
        )

    def _on_bus_message(self, _bus, msg):
        if msg.type == Gst.MessageType.ERROR:
            err, debug = msg.parse_error()
            log.error("GStreamer error: %s (%s)", err, debug)
            was_vaapi = self._using_vaapi
            self._stop_pipeline()
            if was_vaapi and self.client_count > 0:
                log.warning("Falling back to CPU videoconvert/videoscale pipeline")
                self._start_pipeline(use_vaapi=False)
        elif msg.type == Gst.MessageType.EOS:
            log.info("GStreamer EOS")
            self._stop_pipeline()

    def _start_pipeline(self, use_vaapi: bool = True) -> None:
        if self.stop_timer_id is not None:
            GLib.source_remove(self.stop_timer_id)
            self.stop_timer_id = None

        if self.pipeline is not None:
            return

        desc = self._build_pipeline_desc(use_vaapi)
        self._using_vaapi = "vapostproc" in desc
        log.info(
            "Starting camera stream (%d client(s), vaapi=%s, denoise=%g)",
            self.client_count,
            self._using_vaapi,
            DENOISE if self._using_vaapi else 0,
        )
        pipeline = Gst.parse_launch(desc)
        sink = pipeline.get_by_name("sink")
        sink.connect("new-sample", self._on_new_sample)

        bus = pipeline.get_bus()
        bus.add_signal_watch()
        bus.connect("message", self._on_bus_message)

        ret = pipeline.set_state(Gst.State.PLAYING)
        if ret == Gst.StateChangeReturn.FAILURE:
            log.error("Failed to start GStreamer pipeline")
            pipeline.set_state(Gst.State.NULL)
            if self._using_vaapi:
                log.warning("Falling back to CPU videoconvert/videoscale pipeline")
                self._start_pipeline(use_vaapi=False)
            return

        self.pipeline = pipeline

    def _stop_pipeline(self) -> None:
        if self.stop_timer_id is not None:
            GLib.source_remove(self.stop_timer_id)
            self.stop_timer_id = None

        if self.pipeline is None:
            return

        log.info("Stopping camera stream (idle)")
        bus = self.pipeline.get_bus()
        bus.remove_signal_watch()
        self.pipeline.set_state(Gst.State.NULL)
        self.pipeline = None

        # Leave a clean black frame in the loopback buffer
        try:
            os.write(self.fd, BLACK_FRAME)
        except OSError:
            pass

    def _schedule_stop(self) -> None:
        if self.stop_timer_id is not None:
            return

        def _do_stop():
            self.stop_timer_id = None
            if self.client_count == 0:
                self._stop_pipeline()
            return False

        self.stop_timer_id = GLib.timeout_add(STOP_GRACE_MS, _do_stop)

    def _on_v4l2_event(self, _fd, _condition) -> bool:
        while True:
            ev = bytearray(136)
            try:
                fcntl.ioctl(self.fd, VIDIOC_DQEVENT, ev)
            except OSError:
                break
            ev_type = struct.unpack_from("<I", ev, 0)[0]
            if ev_type == V4L2_EVENT_PRI_CLIENT_USAGE:
                count = struct.unpack_from("<I", ev, 8)[0]
                self.client_count = count
                log.info("Client usage changed: %d", count)
                if count > 0:
                    self._start_pipeline()
                else:
                    self._schedule_stop()
        return True

    def run(self) -> None:
        GLib.io_add_watch(self.fd, GLib.IOCondition.PRI, self._on_v4l2_event)
        signal_add = GLibUnix.signal_add if GLibUnix is not None else GLib.unix_signal_add
        signal_add(GLib.PRIORITY_DEFAULT, signal.SIGINT, self._quit)
        signal_add(GLib.PRIORITY_DEFAULT, signal.SIGTERM, self._quit)
        try:
            self.loop.run()
        finally:
            self._stop_pipeline()
            os.close(self.fd)

    def _quit(self) -> bool:
        log.info("Shutting down")
        self.loop.quit()
        return False


def main() -> None:
    Gst.init(None)
    Relay().run()


if __name__ == "__main__":
    main()
