package org.astra.terminal;

import android.app.Activity;
import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import android.content.IntentFilter;
import android.os.BatteryManager;
import android.os.Build;
import android.os.Handler;
import android.os.Looper;
import android.media.AudioManager;
import android.media.ToneGenerator;
import android.os.PowerManager;
import android.view.WindowManager;

import java.text.SimpleDateFormat;
import java.util.Date;
import java.util.Locale;

/** OS battery and wall-clock events for the ASTRA command bar. */
public final class TabletStatus {
    public static void soundMonitoringWarning() {
        Handler main = new Handler(Looper.getMainLooper());
        main.post(() -> {
            try {
                ToneGenerator tone = new ToneGenerator(AudioManager.STREAM_NOTIFICATION, 65);
                tone.startTone(ToneGenerator.TONE_PROP_NACK, 300);
                main.postDelayed(tone::release, 400);
            } catch (RuntimeException ignored) {
                // The visible warning remains available when audio is unavailable.
            }
        });
    }

    public static void playTimerAlert() {
        Handler main = new Handler(Looper.getMainLooper());
        main.post(() -> {
            try {
                ToneGenerator tone = new ToneGenerator(AudioManager.STREAM_ALARM, 85);
                tone.startTone(ToneGenerator.TONE_CDMA_ALERT_CALL_GUARD, 650);
                main.postDelayed(tone::release, 800);
            } catch (RuntimeException ignored) {}
        });
    }

    public static void playRelayChime() {
        Handler main = new Handler(Looper.getMainLooper());
        main.post(() -> {
            try {
                ToneGenerator tone = new ToneGenerator(AudioManager.STREAM_NOTIFICATION, 75);
                tone.startTone(ToneGenerator.TONE_PROP_BEEP2, 240);
                main.postDelayed(tone::release, 350);
            } catch (RuntimeException ignored) {}
        });
    }

    private static boolean registered;

    private TabletStatus() {}

    private static native void batteryChanged(int percent, boolean charging);
    private static native void thermalChanged(int severity);
    private static native void clockChanged(String time, String date, String longClock);

    public static void attach(Context context) {
        if (!(context instanceof Activity)) return;
        Activity activity = (Activity) context;
        activity.runOnUiThread(() -> {
            if (!registered) {
                Context app = activity.getApplicationContext();
                IntentFilter filter = new IntentFilter(Intent.ACTION_BATTERY_CHANGED);
                filter.addAction(Intent.ACTION_TIME_TICK);
                filter.addAction(Intent.ACTION_TIME_CHANGED);
                filter.addAction(Intent.ACTION_TIMEZONE_CHANGED);
                BroadcastReceiver receiver = new BroadcastReceiver() {
                    @Override public void onReceive(Context context, Intent intent) {
                        if (Intent.ACTION_BATTERY_CHANGED.equals(intent.getAction())) {
                            int level = intent.getIntExtra(BatteryManager.EXTRA_LEVEL, -1);
                            int scale = intent.getIntExtra(BatteryManager.EXTRA_SCALE, 0);
                            int status = intent.getIntExtra(BatteryManager.EXTRA_STATUS, BatteryManager.BATTERY_STATUS_UNKNOWN);
                            int plugged = intent.getIntExtra(BatteryManager.EXTRA_PLUGGED, 0);
                            batteryChanged(level >= 0 && scale > 0 ? Math.min(100, Math.round(100f * level / scale)) : -1,
                                status == BatteryManager.BATTERY_STATUS_CHARGING ||
                                    (status == BatteryManager.BATTERY_STATUS_FULL && plugged != 0));
                        } else {
                            updateClock();
                        }
                    }
                };
                if (Build.VERSION.SDK_INT >= 33) app.registerReceiver(receiver, filter, Context.RECEIVER_NOT_EXPORTED);
                else app.registerReceiver(receiver, filter);
                if (Build.VERSION.SDK_INT >= 29) Thermal.observe(app);
                registered = true;
            }
            updateClock();
        });
    }

    public static void configure(Context context, float brightness, boolean awake) {
        if (!(context instanceof Activity)) return;
        Activity activity = (Activity) context;
        activity.runOnUiThread(() -> {
            WindowManager.LayoutParams parameters = activity.getWindow().getAttributes();
            parameters.screenBrightness = brightness;
            if (awake) parameters.flags |= WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON;
            else parameters.flags &= ~WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON;
            activity.getWindow().setAttributes(parameters);
        });
    }

    private static final class Thermal {
        static void observe(Context context) {
            PowerManager power = context.getSystemService(PowerManager.class);
            if (power == null) return;
            try {
                thermalChanged(power.getCurrentThermalStatus());
                power.addThermalStatusListener(context.getMainExecutor(), TabletStatus::thermalChanged);
            } catch (RuntimeException ignored) {
                thermalChanged(-1);
            }
        }
    }

    private static void updateClock() {
        Date now = new Date();
        clockChanged(new SimpleDateFormat("h:mm a", Locale.US).format(now),
            new SimpleDateFormat("EEE · MMM dd", Locale.US).format(now).toUpperCase(Locale.US),
            new SimpleDateFormat("EEEE, MMM d · h:mm a", Locale.US).format(now));
    }
}
