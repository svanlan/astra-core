package org.astra.terminal;

import android.app.Activity;
import android.content.Context;
import android.content.BroadcastReceiver;
import android.content.Intent;
import android.content.IntentFilter;
import android.media.AudioAttributes;
import android.media.AudioFocusRequest;
import android.media.AudioManager;
import android.media.MediaMetadata;
import android.media.session.MediaSession;
import android.media.session.PlaybackState;
import android.os.Build;
import android.os.Handler;
import android.os.Looper;
import android.view.View;
import android.view.ViewGroup;
import android.widget.FrameLayout;
import android.webkit.JavascriptInterface;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceRequest;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.webkit.WebSettings;
import android.net.Uri;
import org.json.JSONObject;
import java.util.concurrent.FutureTask;
import java.util.concurrent.TimeUnit;

/** One primary session; the only web content is the provider's authorized YouTube player.
 * No Core token, account credential, or stream extraction is involved.
 */
public final class NativeMediaBridge {
    private static final Handler UI = new Handler(Looper.getMainLooper());
    private static Activity activity;
    private static AudioManager manager;
    private static AudioFocusRequest focusRequest;
    private static MediaSession session;
    private static WebView web;
    private static int owner;
    private static volatile String loaded = "";
    private static volatile int youtubeState = -1;
    private static volatile String youtubeError = "";
    private static volatile int action;
    private static volatile int focus;
    private static volatile double position;
    private static volatile boolean ready;
    private static volatile int desiredVolume = 40;
    private static BroadcastReceiver receiver;

    private NativeMediaBridge() {}
    public static boolean allowedEmbed(String url) {
        try {
            Uri uri = Uri.parse(url);
            if (!"https".equals(uri.getScheme()) || !"www.youtube.com".equals(uri.getHost())
                    || uri.getPort() != -1 || uri.getUserInfo() != null || uri.getFragment() != null) return false;
            return uri.getPath().matches("/embed/[A-Za-z0-9_-]{11}") && uri.getQuery() == null
                || "/embed/live_stream".equals(uri.getPath())
                   && uri.getQuery() != null && uri.getQuery().matches("channel=UC[A-Za-z0-9_-]{22}");
        } catch (RuntimeException error) { return false; }
    }
    private static void initialize(Context context) {
        if (!(context instanceof Activity)) return;
        Activity nextActivity = (Activity) context;
        if (activity != null && activity != nextActivity) {
            if (web != null) { if (web.getParent() instanceof ViewGroup) ((ViewGroup)web.getParent()).removeView(web); web.destroy(); web = null; loaded = ""; }
            if (session != null) { session.release(); session = null; }
            if (receiver != null) { try { activity.unregisterReceiver(receiver); } catch (RuntimeException ignored) {} receiver = null; }
            if (manager != null && focusRequest != null) manager.abandonAudioFocusRequest(focusRequest);
            manager = null; focusRequest = null;
        }
        activity = nextActivity;
        if (manager != null) return;
        manager = (AudioManager) activity.getSystemService(Context.AUDIO_SERVICE);
        focusRequest = new AudioFocusRequest.Builder(AudioManager.AUDIOFOCUS_GAIN)
            .setAudioAttributes(new AudioAttributes.Builder().setUsage(AudioAttributes.USAGE_MEDIA)
                .setContentType(AudioAttributes.CONTENT_TYPE_MUSIC).build())
            .setWillPauseWhenDucked(true)
            .setOnAudioFocusChangeListener(value -> {
                focus = value;
                if (value < 0) command("pause", 0);
            }, UI).build();
        session = new MediaSession(activity, "ASTRA media");
        session.setFlags(MediaSession.FLAG_HANDLES_MEDIA_BUTTONS | MediaSession.FLAG_HANDLES_TRANSPORT_CONTROLS);
        session.setCallback(new MediaSession.Callback() {
            @Override public void onPlay() { action = 1; }
            @Override public void onPause() { action = 2; }
            @Override public void onStop() { action = 3; }
            @Override public void onSkipToNext() { action = 4; }
            @Override public void onSkipToPrevious() { action = 5; }
        }, UI);
        if (receiver == null) {
            receiver = new BroadcastReceiver() {
                @Override public void onReceive(Context c, Intent intent) { action = 2; command("pause", 0); }
            };
            IntentFilter filter = new IntentFilter(AudioManager.ACTION_AUDIO_BECOMING_NOISY);
            if (Build.VERSION.SDK_INT >= 33) activity.registerReceiver(receiver, filter, Context.RECEIVER_NOT_EXPORTED);
            else activity.registerReceiver(receiver, filter);

        }
    }
    public static void prepare(Context context) { UI.post(() -> initialize(context)); }
    public static boolean requestFocus(Context context) {
        FutureTask<Boolean> task = new FutureTask<>(() -> {
            initialize(context);
            return manager != null && manager.requestAudioFocus(focusRequest) == AudioManager.AUDIOFOCUS_REQUEST_GRANTED;
        });
        if (Looper.myLooper() == Looper.getMainLooper()) task.run(); else UI.post(task);
        try { return task.get(2, TimeUnit.SECONDS); } catch (Exception error) { return false; }
    }
    public static void abandonFocus() {
        if (manager != null && focusRequest != null) manager.abandonAudioFocusRequest(focusRequest);
        if (session != null) session.setActive(false);
    }
    public static void session(String title, boolean playing, long positionMs) {
        UI.post(() -> {
            if (session == null) return;
            session.setMetadata(new MediaMetadata.Builder().putString(MediaMetadata.METADATA_KEY_TITLE, title).build());
            session.setPlaybackState(new PlaybackState.Builder()
                .setActions(PlaybackState.ACTION_PLAY | PlaybackState.ACTION_PAUSE | PlaybackState.ACTION_STOP
                    | PlaybackState.ACTION_SKIP_TO_NEXT | PlaybackState.ACTION_SKIP_TO_PREVIOUS)
                .setState(playing ? PlaybackState.STATE_PLAYING : PlaybackState.STATE_PAUSED, positionMs, playing ? 1 : 0).build());
            session.setActive(true);
        });
    }
    private static final class Events {
        @JavascriptInterface public void state(int value) { youtubeState = value; }
        @JavascriptInterface public void failed(int code) { youtubeError = "YouTube player error " + code; }
        @JavascriptInterface public void ready() { ready = true; command("volume", desiredVolume); }
        @JavascriptInterface public void clock(double seconds) { if (Double.isFinite(seconds)) position = seconds; }
    }
    public static void show(Context context, int id, String url, int x, int y, int width, int height) {
        if (!allowedEmbed(url)) {
            youtubeError = "Unsupported provider embed URL";
            UI.post(() -> { if (web != null) {command("stop",0);web.setVisibility(View.GONE);} ready=false;youtubeState=-1;loaded=""; });
            return;
        }
        UI.post(() -> {
            initialize(context);
            if (activity == null) return;
            owner = id;
            if (web == null) {
                web = new WebView(activity);
                WebSettings settings = web.getSettings();
                settings.setJavaScriptEnabled(true);
                settings.setDomStorageEnabled(true);
                settings.setAllowFileAccess(false);
                settings.setAllowContentAccess(false);
                settings.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
                settings.setMediaPlaybackRequiresUserGesture(true);
                web.addJavascriptInterface(new Events(), "AstraPlayerEvents");
                web.setWebChromeClient(new WebChromeClient());
                web.setWebViewClient(new WebViewClient() {
                    @Override public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
                        // Never launch an external app or offer account login through this player.
                        if (!request.isForMainFrame()) return false;
                        String host = request.getUrl().getHost();
                        return !("https".equals(request.getUrl().getScheme()) && "www.youtube.com".equals(host)
                            && request.getUrl().getPath().startsWith("/embed/"));
                    }
                });
                activity.addContentView(web, new FrameLayout.LayoutParams(width, height));
            }
            FrameLayout.LayoutParams layout = new FrameLayout.LayoutParams(Math.max(200, width), Math.max(200, height));
            layout.leftMargin = x; layout.topMargin = y;
            web.setLayoutParams(layout);
            web.setVisibility(View.VISIBLE);
            web.onResume();
            if (!loaded.equals(url)) {
                loaded = url; ready = false; youtubeState = -1; youtubeError = ""; position = 0;
                // YouTube requires the embedding app's actual registered package identity as Referer.
                String origin = "https://" + activity.getPackageName();
                String embed = url + (url.contains("?") ? "&" : "?")
                    + "enablejsapi=1&playsinline=1&fs=0&origin=" + Uri.encode(origin);
                String document = "<!doctype html><html><head><meta name='viewport' content='width=device-width,initial-scale=1'>"
                    + "<style>html,body{margin:0;width:100%;height:100%;background:black}iframe{border:0;width:100%;height:100%}</style></head>"
                    + "<body><iframe id='player' src='" + embed.replace("&", "&amp;")
                    + "' allow='autoplay; encrypted-media; picture-in-picture' allowfullscreen></iframe>"
                    + "<script src='https://www.youtube.com/iframe_api'></script><script>var player;"
                    + "function onYouTubeIframeAPIReady(){player=new YT.Player('player',{events:{"
                    + "onReady:function(){AstraPlayerEvents.ready()},onStateChange:function(e){AstraPlayerEvents.state(e.data)},"
                    + "onError:function(e){AstraPlayerEvents.failed(e.data)}}})}"
                    + "setInterval(function(){if(player&&player.getCurrentTime)AstraPlayerEvents.clock(player.getCurrentTime())},500);"
                    + "</script></body></html>";
                web.loadDataWithBaseURL(origin + "/", document, "text/html", "UTF-8", null);
            }
        });
    }
    public static void reset() { UI.post(() -> { loaded = ""; youtubeError = ""; ready = false; youtubeState = -1; }); }
    public static void hide(int id) {
        UI.postDelayed(() -> {
            if (owner != id || web == null) return; // Fullscreen handoff reuses the same player.
            command("pause", 0);
            web.setVisibility(View.GONE);
            web.onPause();
        }, 120);
    }
    public static void command(String command, int value) {
        if ("volume".equals(command)) desiredVolume = Math.max(0, Math.min(100, value));
        UI.post(() -> {
            if (web == null) return;
            String js;
            switch (command) {
                case "play": js = "if(player&&player.playVideo)player.playVideo()"; break;
                case "pause": js = "if(player&&player.pauseVideo)player.pauseVideo()"; break;
                case "stop": js = "if(player&&player.stopVideo)player.stopVideo()"; break;
                case "volume": js = "if(player&&player.setVolume)player.setVolume(" + Math.max(0,Math.min(100,value)) + ")"; break;
                default: return;
            }
            web.evaluateJavascript(js, null);
        });
    }
    public static String loadedUrl() { return loaded; }
    public static String poll() {
        try {
            JSONObject result = new JSONObject();
            result.put("embed_url", loaded);
            result.put("state", youtubeState); result.put("error", youtubeError); result.put("ready", ready);
            result.put("position", position); result.put("action", action); result.put("focus", focus);
            action = 0; focus = 0;
            return result.toString();
        } catch (Exception error) { return "{}"; }
    }
    public static String webViewVersion(Context context) {
        if (Build.VERSION.SDK_INT >= 26 && WebView.getCurrentWebViewPackage() != null)
            return WebView.getCurrentWebViewPackage().versionName;
        return "Unavailable";
    }
}
