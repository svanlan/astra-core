package org.astra.terminal;

import android.content.Context;
import android.media.AudioAttributes;
import android.media.MediaPlayer;
import android.os.Handler;
import android.os.Looper;
import android.speech.tts.TextToSpeech;
import java.util.Locale;

/** Instant, interruptible speech playback dedicated to ASTRA-KIDS.
 * Prefers natural ASTRA Core neural Kokoro WAV playback via MediaPlayer (cached locally),
 * falling back to on-device Android TTS only when offline or Core TTS is unreachable.
 */
public final class KidsSpeech {
    private static final Handler UI = new Handler(Looper.getMainLooper());
    private static TextToSpeech tts;
    private static MediaPlayer player;
    private static boolean ready = false;
    private static String pendingText = null;

    private KidsSpeech() {}

    private static void releasePlayerLocked() {
        if (player != null) {
            try { player.stop(); } catch (Exception ignored) {}
            try { player.reset(); } catch (Exception ignored) {}
            try { player.release(); } catch (Exception ignored) {}
            player = null;
        }
    }

    private static void readAll(String text) {
        int limit = TextToSpeech.getMaxSpeechInputLength() - 1;
        for (int start = 0; start < text.length();) {
            int end = Math.min(text.length(), start + limit);
            if (end < text.length()) {
                int space = text.lastIndexOf(' ', end - 1);
                if (space > start) end = space + 1;
                if (Character.isHighSurrogate(text.charAt(end - 1))) --end;
            }
            tts.speak(text.substring(start, end), start == 0 ? TextToSpeech.QUEUE_FLUSH : TextToSpeech.QUEUE_ADD,
                    null, "kids_" + System.currentTimeMillis() + "_" + start);
            start = end;
        }
    }

    private static void ensureInit(Context context) {
        if (tts != null || context == null) return;
        Context app = context.getApplicationContext();
        tts = new TextToSpeech(app, status -> {
            if (status == TextToSpeech.SUCCESS && tts != null) {
                tts.setLanguage(Locale.US);
                tts.setPitch(1.04f);
                tts.setSpeechRate(0.98f);
                ready = true;
                if (pendingText != null) {
                    String toSpeak = pendingText;
                    pendingText = null;
                    readAll(toSpeak);
                }
            }
        });
    }

    public static void playFile(Context context, String filePath) {
        if (filePath == null || filePath.trim().isEmpty()) return;
        final String path = filePath.trim();
        UI.post(() -> {
            pendingText = null;
            if (tts != null) {
                try { tts.stop(); } catch (Exception ignored) {}
            }
            releasePlayerLocked();
            MediaPlayer mp = new MediaPlayer();
            try {
                mp.setAudioAttributes(new AudioAttributes.Builder()
                        .setUsage(AudioAttributes.USAGE_MEDIA)
                        .setContentType(AudioAttributes.CONTENT_TYPE_SPEECH)
                        .build());
                mp.setDataSource(path);
                mp.setOnCompletionListener(done -> {
                    if (player == done) {
                        releasePlayerLocked();
                    } else {
                        try { done.release(); } catch (Exception ignored) {}
                    }
                });
                mp.setOnErrorListener((errMp, what, extra) -> {
                    if (player == errMp) {
                        releasePlayerLocked();
                    } else {
                        try { errMp.release(); } catch (Exception ignored) {}
                    }
                    return true;
                });
                mp.prepare();
                player = mp;
                mp.start();
            } catch (Exception ignored) {
                try { mp.release(); } catch (Exception ignored2) {}
            }
        });
    }

    public static void speak(Context context, String text) {
        if (text == null) return;
        String clean = text.trim();
        if (clean.isEmpty()) return;
        UI.post(() -> {
            releasePlayerLocked();
            ensureInit(context);
            if (ready && tts != null) {
                readAll(clean);
            } else {
                pendingText = clean;
            }
        });
    }

    public static void stop() {
        UI.post(() -> {
            pendingText = null;
            releasePlayerLocked();
            if (tts != null) {
                try { tts.stop(); } catch (Exception ignored) {}
            }
        });
    }
}
