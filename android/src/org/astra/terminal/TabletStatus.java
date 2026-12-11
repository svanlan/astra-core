package org.astra.terminal;

import android.app.Activity;
import android.app.PendingIntent;
import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import android.content.IntentFilter;
import android.content.pm.PackageInstaller;
import android.net.Uri;
import android.os.BatteryManager;
import android.os.Build;
import android.os.Handler;
import android.os.Looper;
import android.media.AudioManager;
import android.media.ToneGenerator;
import android.os.PowerManager;
import android.provider.Settings;
import android.util.Log;
import android.view.WindowManager;

import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.security.MessageDigest;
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

    private static final String ACTION_OTA_RESULT = "org.astra.terminal.OTA_INSTALL_RESULT";
    private static boolean otaReceiverRegistered = false;

    public static void installOtaApk(Context context, String downloadUrl, String expectedSha256) {
        if (context == null || downloadUrl == null || downloadUrl.isEmpty()) return;
        final Context appCtx = context.getApplicationContext();
        synchronized (TabletStatus.class) {
            if (!otaReceiverRegistered) {
                BroadcastReceiver rx = new BroadcastReceiver() {
                    @Override
                    public void onReceive(Context ctx, Intent intent) {
                        int status = intent.getIntExtra(PackageInstaller.EXTRA_STATUS, PackageInstaller.STATUS_FAILURE);
                        if (status == PackageInstaller.STATUS_PENDING_USER_ACTION) {
                            Intent confirm = intent.getParcelableExtra(Intent.EXTRA_INTENT);
                            if (confirm != null) {
                                confirm.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                                ctx.startActivity(confirm);
                            }
                        } else if (status != PackageInstaller.STATUS_SUCCESS) {
                            Log.w("ASTRA_OTA", "PackageInstaller status=" + status + " msg=" + intent.getStringExtra(PackageInstaller.EXTRA_STATUS_MESSAGE));
                        }
                    }
                };
                IntentFilter filter = new IntentFilter(ACTION_OTA_RESULT);
                if (Build.VERSION.SDK_INT >= 33) appCtx.registerReceiver(rx, filter, Context.RECEIVER_NOT_EXPORTED);
                else appCtx.registerReceiver(rx, filter);
                otaReceiverRegistered = true;
            }
        }
        new Thread(() -> {
            File apkFile = new File(appCtx.getCacheDir(), "astra-ota-update.apk");
            try {
                if (Build.VERSION.SDK_INT >= 26 && !appCtx.getPackageManager().canRequestPackageInstalls()) {
                    Intent perm = new Intent(Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES,
                        Uri.parse("package:" + appCtx.getPackageName()));
                    perm.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                    appCtx.startActivity(perm);
                    return;
                }
                HttpURLConnection conn = (HttpURLConnection) new URL(downloadUrl).openConnection();
                conn.setConnectTimeout(15000);
                conn.setReadTimeout(60000);
                if (conn.getResponseCode() != 200) {
                    Log.w("ASTRA_OTA", "APK download HTTP " + conn.getResponseCode());
                    return;
                }
                MessageDigest digest = MessageDigest.getInstance("SHA-256");
                try (InputStream in = conn.getInputStream(); FileOutputStream out = new FileOutputStream(apkFile)) {
                    byte[] buf = new byte[32768];
                    int n;
                    while ((n = in.read(buf)) > 0) {
                        digest.update(buf, 0, n);
                        out.write(buf, 0, n);
                    }
                }
                if (expectedSha256 != null && !expectedSha256.isEmpty()) {
                    StringBuilder hex = new StringBuilder();
                    for (byte b : digest.digest()) hex.append(String.format("%02x", b));
                    if (!hex.toString().equalsIgnoreCase(expectedSha256.trim())) {
                        Log.e("ASTRA_OTA", "SHA-256 mismatch; aborting OTA install");
                        apkFile.delete();
                        return;
                    }
                }
                PackageInstaller installer = appCtx.getPackageManager().getPackageInstaller();
                PackageInstaller.SessionParams params = new PackageInstaller.SessionParams(
                    PackageInstaller.SessionParams.MODE_FULL_INSTALL);
                int sessionId = installer.createSession(params);
                try (PackageInstaller.Session session = installer.openSession(sessionId)) {
                    try (OutputStream out = session.openWrite("astra-ota.apk", 0, apkFile.length());
                         FileInputStream in = new FileInputStream(apkFile)) {
                        byte[] buf = new byte[32768];
                        int n;
                        while ((n = in.read(buf)) > 0) out.write(buf, 0, n);
                        session.fsync(out);
                    }
                    Intent cb = new Intent(ACTION_OTA_RESULT).setPackage(appCtx.getPackageName());
                    int flags = Build.VERSION.SDK_INT >= 31
                        ? (PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_MUTABLE)
                        : PendingIntent.FLAG_UPDATE_CURRENT;
                    PendingIntent pi = PendingIntent.getBroadcast(appCtx, sessionId, cb, flags);
                    session.commit(pi.getIntentSender());
                }
            } catch (Exception e) {
                Log.e("ASTRA_OTA", "OTA install failed: " + e.getMessage());
            }
        }, "astra-ota-download").start();
    }

    private static void updateClock() {
        Date now = new Date();
        clockChanged(new SimpleDateFormat("h:mm a", Locale.US).format(now),
            new SimpleDateFormat("EEE · MMM dd", Locale.US).format(now).toUpperCase(Locale.US),
            new SimpleDateFormat("EEEE, MMM d · h:mm a", Locale.US).format(now));
    }
}
