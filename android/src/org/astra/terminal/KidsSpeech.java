package org.astra.terminal;

import android.content.Context;
import android.os.Handler;
import android.os.Looper;
import android.speech.tts.TextToSpeech;
import java.util.Locale;

/** Instant, zero-latency on-device Android TTS dedicated to ASTRA-KIDS Learn & Discover.
 * Uses QUEUE_FLUSH so rapid child taps immediately interrupt and speak the new item without stalling.
 */
public final class KidsSpeech {
    private static final Handler UI = new Handler(Looper.getMainLooper());
    private static TextToSpeech tts;
    private static boolean ready = false;
    private static String pendingText = null;

    private KidsSpeech() {}

    private static void ensureInit(Context context) {
        if (tts != null || context == null) return;
        Context app = context.getApplicationContext();
        tts = new TextToSpeech(app, status -> {
            if (status == TextToSpeech.SUCCESS && tts != null) {
                tts.setLanguage(Locale.US);
                tts.setPitch(1.06f);
                tts.setSpeechRate(0.96f);
                ready = true;
                if (pendingText != null) {
                    String toSpeak = pendingText;
                    pendingText = null;
                    tts.speak(toSpeak, TextToSpeech.QUEUE_FLUSH, null, "kids_" + System.currentTimeMillis());
                }
            }
        });
    }

    public static void speak(Context context, String text) {
        if (text == null) return;
        String clean = text.trim();
        if (clean.isEmpty()) return;
        UI.post(() -> {
            ensureInit(context);
            if (ready && tts != null) {
                tts.speak(clean, TextToSpeech.QUEUE_FLUSH, null, "kids_" + System.currentTimeMillis());
            } else {
                pendingText = clean;
            }
        });
    }

    public static void stop() {
        UI.post(() -> {
            pendingText = null;
            if (tts != null) {
                try { tts.stop(); } catch (Exception ignored) {}
            }
        });
    }
}
