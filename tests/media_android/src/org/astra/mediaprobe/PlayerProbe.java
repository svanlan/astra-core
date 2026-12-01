package org.astra.mediaprobe;
import android.app.Activity;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.media.MediaPlayer;
import android.content.res.AssetFileDescriptor;
import android.widget.FrameLayout;
import android.widget.TextView;
import android.graphics.Color;
import android.view.Gravity;
import android.util.DisplayMetrics;
import org.json.JSONObject;
import java.io.FileOutputStream;
import org.astra.terminal.NativeMediaBridge;

/** Separate UID and app data. Only public NASA/receiver data; never loads ASTRA credentials. */
public final class PlayerProbe extends Activity {
    private final Handler timer = new Handler(Looper.getMainLooper());
    private TextView status;
    private MediaPlayer audio;
    private String mode;
    private double firstPosition = -1;
    private boolean audioPrepared;
    private String audioError = "";
    private void record(JSONObject result) {
        try (FileOutputStream output = openFileOutput("playback-result.json", MODE_PRIVATE)) {
            output.write(result.toString().getBytes("UTF-8"));
        } catch (Exception error) { /* No credentials or internal errors are logged. */ }
    }
    @Override public void onCreate(Bundle saved) {
        super.onCreate(saved);
        mode = getIntent().getStringExtra("mode");
        if (mode == null) mode = "youtube";
        FrameLayout root = new FrameLayout(this);
        root.setBackgroundColor(Color.BLACK);
        status = new TextView(this);
        status.setTextColor(Color.GREEN);status.setTextSize(18);
        FrameLayout.LayoutParams text = new FrameLayout.LayoutParams(-1, 160, Gravity.BOTTOM);
        root.addView(status, text);setContentView(root);
        NativeMediaBridge.prepare(this);
        if ("audio".equals(mode) || "radio".equals(mode)) {
            NativeMediaBridge.requestFocus(this);
            try {
                audio = new MediaPlayer();
                audio.setVolume(0,0); // Decode test is deliberately silent.
                if ("radio".equals(mode)) {
                    String source = getIntent().getStringExtra("url");
                    if (!"http://raps.mbo.org.au:8000/jove.ogg".equals(source)) throw new IllegalArgumentException("Unapproved test source");
                    audio.setDataSource(source);
                } else {
                    AssetFileDescriptor source = getAssets().openFd("jove-solar-2000.mp3");
                    audio.setDataSource(source.getFileDescriptor(), source.getStartOffset(), source.getLength());
                    source.close();
                }
                audio.setOnPreparedListener(player -> {audioPrepared=true;player.start();});
                audio.setOnErrorListener((player, what, extra) -> {audioError="Android decoder error " + what + "/" + extra;return true;});
                audio.prepareAsync();
            } catch (Exception error) { status.setText("Audio probe failed: " + error.getClass().getSimpleName()); }
        } else {
            final String url = getIntent().getStringExtra("url");
            DisplayMetrics metrics = new DisplayMetrics();getWindowManager().getDefaultDisplay().getMetrics(metrics);
            NativeMediaBridge.show(this, 77, url, 0, 0, metrics.widthPixels, metrics.heightPixels-180);
        }
        timer.postDelayed(new Runnable() {
            @Override public void run() {
                try {
                    JSONObject result = audio != null ? new JSONObject() : new JSONObject(NativeMediaBridge.poll());
                    result.put("mode", mode);result.put("requested_url", getIntent().getStringExtra("url"));result.put("webview",NativeMediaBridge.webViewVersion(PlayerProbe.this));
                    if (audio != null) {result.put("native_audio_playing",audioPrepared && audio.isPlaying());result.put("position_ms",audioPrepared?audio.getCurrentPosition():0);result.put("error",audioError);}
                    if (result.optInt("state") == 1 && firstPosition < 0) firstPosition = result.optDouble("position");
                    result.put("passed", audio != null ? audioPrepared && audio.isPlaying() && audio.getCurrentPosition()>1500 :
                        result.optInt("state")==1 && firstPosition>=0 && result.optDouble("position")>firstPosition+1.5);
                    status.setText(result.toString());record(result);
                } catch (Exception error) {status.setText("Probe status unavailable");}
                timer.postDelayed(this, 750);
            }
        }, 750);
    }
    @Override public void onPause() {
        super.onPause();
        NativeMediaBridge.command("pause",0);
        if (audio!=null && audio.isPlaying())audio.pause();
    }
    @Override public void onDestroy() {
        timer.removeCallbacksAndMessages(null);
        if(audio!=null)audio.release();NativeMediaBridge.hide(77);NativeMediaBridge.abandonFocus();
        super.onDestroy();
    }
}
