package com.ezover.rousangpt;

import android.content.Context;
import android.media.AudioFormat;
import android.media.MediaCodec;
import android.media.MediaCodecInfo;
import android.media.MediaExtractor;
import android.media.MediaFormat;
import android.media.MediaMuxer;
import android.os.Build;
import android.text.TextUtils;

import java.io.BufferedInputStream;
import java.io.BufferedOutputStream;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;

/** What Python needs from Android (phone/phone_start.py): its folders, the recordings in the package, and the sound converter. */
public class Phone {
    private static final int WAIT = 10_000;                 // microseconds
    private static final long STUCK = 30_000;               // milliseconds without any progress
    private static final int SILENT_START = 2048;           // an AAC file begins with this much silence by itself

    private final Context context;

    public Phone(Context context) {
        this.context = context.getApplicationContext();
    }

    public String files() {
        return context.getFilesDir().getAbsolutePath();
    }

    public String cache() {
        return context.getCacheDir().getAbsolutePath();
    }

    /** The names of the recordings, with a space between them. */
    public String recordings() throws IOException {
        String[] names = context.getAssets().list("voice");
        return names == null ? "" : TextUtils.join(" ", names);
    }

    public void copyRecording(String name, String path) throws IOException {
        try (InputStream in = context.getAssets().open("voice/" + name); OutputStream out = new FileOutputStream(path)) {
            byte[] some = new byte[1 << 16];
            for (int n; (n = in.read(some)) > 0; ) {
                out.write(some, 0, n);
            }
        }
    }

    /** Any sound file as plain 16-bit numbers. Returns "samples a second" and "channels", with a space between them. */
    public String decode(String path, String raw) throws IOException {
        MediaExtractor from = new MediaExtractor();
        MediaCodec codec = null;
        try (OutputStream out = new BufferedOutputStream(new FileOutputStream(raw), 1 << 16)) {
            from.setDataSource(path);
            MediaFormat format = null;
            for (int i = 0; i < from.getTrackCount() && format == null; i++) {
                String kind = from.getTrackFormat(i).getString(MediaFormat.KEY_MIME);
                if (kind != null && kind.startsWith("audio/")) {
                    format = from.getTrackFormat(i);
                    from.selectTrack(i);
                }
            }
            if (format == null) {
                throw new IOException("there is no sound in this file");
            }
            codec = MediaCodec.createDecoderByType(format.getString(MediaFormat.KEY_MIME));
            codec.configure(format, null, null, 0);
            codec.start();
            int rate = format.getInteger(MediaFormat.KEY_SAMPLE_RATE);
            int channels = format.getInteger(MediaFormat.KEY_CHANNEL_COUNT);
            boolean fractions = false, allIn = false;
            MediaCodec.BufferInfo about = new MediaCodec.BufferInfo();
            long moved = System.currentTimeMillis();
            while (true) {
                if (!allIn) {
                    int i = codec.dequeueInputBuffer(WAIT);
                    if (i >= 0) {
                        int size = from.readSampleData(codec.getInputBuffer(i), 0);
                        allIn = size < 0;
                        codec.queueInputBuffer(i, 0, Math.max(size, 0), allIn ? 0 : from.getSampleTime(),
                                allIn ? MediaCodec.BUFFER_FLAG_END_OF_STREAM : 0);
                        from.advance();
                        moved = System.currentTimeMillis();
                    }
                }
                int o = codec.dequeueOutputBuffer(about, WAIT);
                if (o == MediaCodec.INFO_OUTPUT_FORMAT_CHANGED) {
                    MediaFormat now = codec.getOutputFormat();
                    rate = now.getInteger(MediaFormat.KEY_SAMPLE_RATE);
                    channels = now.getInteger(MediaFormat.KEY_CHANNEL_COUNT);
                    fractions = now.containsKey(MediaFormat.KEY_PCM_ENCODING)
                            && now.getInteger(MediaFormat.KEY_PCM_ENCODING) == AudioFormat.ENCODING_PCM_FLOAT;
                } else if (o >= 0) {
                    ByteBuffer sound = codec.getOutputBuffer(o);
                    sound.position(about.offset);
                    sound.limit(about.offset + about.size);
                    write(sound.order(ByteOrder.nativeOrder()), fractions, out);
                    codec.releaseOutputBuffer(o, false);
                    moved = System.currentTimeMillis();
                    if ((about.flags & MediaCodec.BUFFER_FLAG_END_OF_STREAM) != 0) {
                        return rate + " " + channels;
                    }
                }
                if (System.currentTimeMillis() - moved > STUCK) {
                    throw new IOException("the converter does not answer");
                }
            }
        } finally {
            if (codec != null) {
                codec.release();
            }
            from.release();
        }
    }

    private static void write(ByteBuffer sound, boolean fractions, OutputStream out) throws IOException {
        byte[] some;
        if (fractions) {
            some = new byte[sound.remaining() / 2];
            ByteBuffer to = ByteBuffer.wrap(some).order(ByteOrder.LITTLE_ENDIAN);
            while (sound.remaining() >= 4) {
                to.putShort((short) Math.round(Math.max(-1f, Math.min(1f, sound.getFloat())) * 32767));
            }
        } else {
            some = new byte[sound.remaining()];
            sound.get(some);
        }
        out.write(some);
    }

    /** Plain 16-bit numbers (one channel) as a small sound file: AAC in an .m4a. */
    public void encode(String raw, int rate, String path) throws IOException {
        MediaFormat format = MediaFormat.createAudioFormat(MediaFormat.MIMETYPE_AUDIO_AAC, rate, 1);
        format.setInteger(MediaFormat.KEY_AAC_PROFILE, MediaCodecInfo.CodecProfileLevel.AACObjectLC);
        format.setInteger(MediaFormat.KEY_BIT_RATE, 48_000);
        format.setInteger(MediaFormat.KEY_MAX_INPUT_SIZE, 1 << 14);
        MediaCodec codec = MediaCodec.createEncoderByType(MediaFormat.MIMETYPE_AUDIO_AAC);
        MediaMuxer file = new MediaMuxer(path, MediaMuxer.OutputFormat.MUXER_OUTPUT_MPEG_4);
        boolean begun = false;
        try (InputStream in = new BufferedInputStream(new FileInputStream(raw), 1 << 16)) {
            codec.configure(format, null, null, MediaCodec.CONFIGURE_FLAG_ENCODE);
            codec.start();
            for (long left = SILENT_START * 2L; left > 0; ) {      // so that the voice does not come late
                long n = in.skip(left);
                if (n <= 0) {
                    break;
                }
                left -= n;
            }
            long samples = 0, moved = System.currentTimeMillis();
            boolean allIn = false;
            int track = -1;
            byte[] some = new byte[1 << 13];
            MediaCodec.BufferInfo about = new MediaCodec.BufferInfo();
            while (true) {
                if (!allIn) {
                    int i = codec.dequeueInputBuffer(WAIT);
                    if (i >= 0) {
                        ByteBuffer to = codec.getInputBuffer(i);
                        to.clear();
                        int n = full(in, some, Math.min(some.length, to.remaining() / 2 * 2));
                        to.put(some, 0, n);
                        allIn = n == 0;
                        codec.queueInputBuffer(i, 0, n, samples * 1_000_000L / rate, allIn ? MediaCodec.BUFFER_FLAG_END_OF_STREAM : 0);
                        samples += n / 2;
                        moved = System.currentTimeMillis();
                    }
                }
                int o = codec.dequeueOutputBuffer(about, WAIT);
                if (o == MediaCodec.INFO_OUTPUT_FORMAT_CHANGED) {
                    track = file.addTrack(codec.getOutputFormat());
                    file.start();
                    begun = true;
                } else if (o >= 0) {
                    boolean isSound = (about.flags & MediaCodec.BUFFER_FLAG_CODEC_CONFIG) == 0 && about.size > 0;
                    if (isSound && begun) {
                        ByteBuffer packet = codec.getOutputBuffer(o);
                        packet.position(about.offset);
                        packet.limit(about.offset + about.size);
                        file.writeSampleData(track, packet, about);
                    }
                    codec.releaseOutputBuffer(o, false);
                    moved = System.currentTimeMillis();
                    if ((about.flags & MediaCodec.BUFFER_FLAG_END_OF_STREAM) != 0) {
                        break;
                    }
                }
                if (System.currentTimeMillis() - moved > STUCK) {
                    throw new IOException("the converter does not answer");
                }
            }
            if (begun) {
                file.stop();
            }
        } finally {
            codec.release();
            file.release();
        }
        if (!begun) {
            throw new IOException("there was no sound to save");
        }
    }

    /** Reads until `most` bytes are there or the file ends: a sample is never cut in two. */
    private static int full(InputStream in, byte[] to, int most) throws IOException {
        int have = 0;
        for (int n; have < most && (n = in.read(to, have, most - have)) > 0; ) {
            have += n;
        }
        return have / 2 * 2;
    }

    /** For the log, when something goes wrong. */
    static String about() {
        return Build.MANUFACTURER + " " + Build.MODEL + ", Android " + Build.VERSION.RELEASE;
    }
}
