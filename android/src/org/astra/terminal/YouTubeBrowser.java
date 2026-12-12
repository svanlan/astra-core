package org.astra.terminal;

import android.app.Activity;
import android.app.Dialog;
import android.content.Context;
import android.graphics.Color;
import android.net.Uri;
import android.os.Build;
import android.os.Handler;
import android.os.Looper;
import android.view.KeyEvent;
import android.view.View;
import android.view.ViewGroup;
import android.view.Window;
import android.view.WindowInsets;
import android.view.WindowManager;
import android.webkit.CookieManager;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceError;
import android.webkit.WebResourceRequest;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.Button;
import android.widget.FrameLayout;
import android.widget.LinearLayout;
import android.widget.TextView;
import java.util.Arrays;
import java.util.HashSet;
import java.util.Locale;
import java.util.Set;

public final class YouTubeBrowser {
    private static final Handler UI = new Handler(Looper.getMainLooper());
    private static Dialog active;
    private static WebView embeddedWeb;
    private static FrameLayout embeddedContainer;
    private static View embeddedFullscreen;
    private static WebChromeClient.CustomViewCallback embeddedFullscreenCb;
    private static Activity embeddedActivity;
    private static int embeddedOwner = 0;
    private static boolean embeddedLoaded = false;
    private static final Set<String> ALLOWED_HOSTS = new HashSet<>(Arrays.asList(
        "youtube.com",
        "www.youtube.com",
        "m.youtube.com",
        "music.youtube.com",
        "studio.youtube.com",
        "youtu.be",
        "accounts.google.com",
        "accounts.youtube.com",
        "myaccount.google.com",
        "consent.youtube.com",
        "gds.google.com",
        "policies.google.com",
        "support.google.com"
    ));

    private YouTubeBrowser() {}

    public static void close() {
        UI.post(() -> {
            if (active != null) active.dismiss();
            if (embeddedWeb != null) {
                if (embeddedFullscreen != null && embeddedActivity != null) {
                    ViewGroup decor = (ViewGroup) embeddedActivity.getWindow().getDecorView();
                    decor.removeView(embeddedFullscreen);
                    embeddedFullscreen = null;
                    if (embeddedFullscreenCb != null) {
                        embeddedFullscreenCb.onCustomViewHidden();
                        embeddedFullscreenCb = null;
                    }
                }
                embeddedWeb.onPause();
                embeddedWeb.setVisibility(View.GONE);
                if (embeddedContainer != null) embeddedContainer.setVisibility(View.GONE);
            }
        });
    }

    public static void showEmbedded(Context context, int id, String address, int x, int y, int width, int height) {
        if (!(context instanceof Activity)) return;
        Activity activity = (Activity) context;
        String target = (address == null || address.trim().isEmpty()) ? "https://www.youtube.com/" : address.trim();
        Uri initial = Uri.parse(target);
        if (!allowedHost(initial)) target = "https://www.youtube.com/";
        final String finalUrl = target;
        UI.post(() -> {
            if (activity.isFinishing() || activity.isDestroyed()) return;
            if (embeddedActivity != null && embeddedActivity != activity && embeddedContainer != null) {
                if (embeddedContainer.getParent() instanceof ViewGroup) {
                    ((ViewGroup) embeddedContainer.getParent()).removeView(embeddedContainer);
                }
                if (embeddedWeb != null) embeddedWeb.destroy();
                embeddedWeb = null;
                embeddedContainer = null;
                embeddedLoaded = false;
            }
            embeddedActivity = activity;
            embeddedOwner = id;
            if (embeddedWeb == null) {
                embeddedContainer = new FrameLayout(activity);
                embeddedContainer.setBackgroundColor(Color.parseColor("#0B0F1A"));
                embeddedWeb = new WebView(activity);
                WebSettings settings = embeddedWeb.getSettings();
                settings.setJavaScriptEnabled(true);
                settings.setDomStorageEnabled(true);
                settings.setDatabaseEnabled(true);
                settings.setAllowFileAccess(false);
                settings.setAllowContentAccess(false);
                settings.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
                settings.setSupportMultipleWindows(false);
                settings.setMediaPlaybackRequiresUserGesture(false);
                settings.setLoadWithOverviewMode(true);
                settings.setUseWideViewPort(true);
                String ua = settings.getUserAgentString();
                if (ua != null) {
                    ua = ua.replace("; wv)", ")").replace("Version/4.0 ", "");
                    settings.setUserAgentString(ua);
                }
                CookieManager cookies = CookieManager.getInstance();
                cookies.setAcceptCookie(true);
                cookies.setAcceptThirdPartyCookies(embeddedWeb, true);

                embeddedWeb.setWebViewClient(new WebViewClient() {
                    @Override public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
                        if (!request.isForMainFrame() || allowedHost(request.getUrl())) return false;
                        return true;
                    }
                    @Override public void onPageFinished(WebView view, String url) {
                        CookieManager.getInstance().flush();
                    }
                });
                embeddedWeb.setWebChromeClient(new WebChromeClient() {
                    @Override public void onShowCustomView(View view, CustomViewCallback callback) {
                        if (embeddedFullscreen != null) { callback.onCustomViewHidden(); return; }
                        embeddedFullscreen = view;
                        embeddedFullscreenCb = callback;
                        ViewGroup decor = (ViewGroup) activity.getWindow().getDecorView();
                        decor.addView(view, new FrameLayout.LayoutParams(
                            ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));
                    }
                    @Override public void onHideCustomView() {
                        if (embeddedFullscreen == null) return;
                        ViewGroup decor = (ViewGroup) activity.getWindow().getDecorView();
                        decor.removeView(embeddedFullscreen);
                        embeddedFullscreen = null;
                        CustomViewCallback cb = embeddedFullscreenCb;
                        embeddedFullscreenCb = null;
                        if (cb != null) cb.onCustomViewHidden();
                    }
                });
                embeddedContainer.addView(embeddedWeb, new FrameLayout.LayoutParams(
                    ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));
                activity.addContentView(embeddedContainer, new FrameLayout.LayoutParams(
                    Math.max(200, width), Math.max(200, height)));
            }
            FrameLayout.LayoutParams layout = new FrameLayout.LayoutParams(
                Math.max(200, width), Math.max(200, height));
            layout.leftMargin = Math.max(0, x);
            layout.topMargin = Math.max(0, y);
            embeddedContainer.setLayoutParams(layout);
            embeddedContainer.setVisibility(View.VISIBLE);
            embeddedWeb.setVisibility(View.VISIBLE);
            embeddedWeb.onResume();
            embeddedWeb.resumeTimers();
            if (!embeddedLoaded) {
                embeddedLoaded = true;
                embeddedWeb.loadUrl(finalUrl);
            }
        });
    }

    public static void hideEmbedded(int id) {
        UI.post(() -> {
            if (embeddedOwner != id || embeddedWeb == null) return;
            if (embeddedFullscreen != null && embeddedActivity != null) {
                ViewGroup decor = (ViewGroup) embeddedActivity.getWindow().getDecorView();
                decor.removeView(embeddedFullscreen);
                embeddedFullscreen = null;
                if (embeddedFullscreenCb != null) {
                    embeddedFullscreenCb.onCustomViewHidden();
                    embeddedFullscreenCb = null;
                }
            }
            // Pause any playing HTML5 YouTube video cleanly when hidden
            embeddedWeb.evaluateJavascript(
                "(function(){try{document.querySelectorAll('video,audio').forEach(function(m){m.pause();});}catch(e){}})();",
                null
            );
            CookieManager.getInstance().flush();
            embeddedWeb.onPause();
            embeddedWeb.setVisibility(View.GONE);
            if (embeddedContainer != null) embeddedContainer.setVisibility(View.GONE);
        });
    }

    public static void navEmbedded(String action) {
        UI.post(() -> {
            if (embeddedWeb == null) return;
            if ("back".equals(action)) {
                if (embeddedWeb.canGoBack()) embeddedWeb.goBack();
            } else if ("forward".equals(action)) {
                if (embeddedWeb.canGoForward()) embeddedWeb.goForward();
            } else if ("home".equals(action)) {
                embeddedWeb.loadUrl("https://www.youtube.com/");
            } else if ("reload".equals(action)) {
                embeddedWeb.reload();
            }
        });
    }

    private static boolean allowedHost(Uri url) {
        if (url == null || !"https".equalsIgnoreCase(url.getScheme())) return false;
        if (url.getUserInfo() != null || (url.getPort() != -1 && url.getPort() != 443)) return false;
        String host = url.getHost();
        if (host == null) return false;
        host = host.toLowerCase(Locale.ROOT);
        return ALLOWED_HOSTS.contains(host) || host.endsWith(".youtube.com") || host.endsWith(".google.com");
    }

    public static void open(Context context, String address) {
        if (!(context instanceof Activity)) return;
        Activity activity = (Activity) context;
        Uri initial = Uri.parse(address);
        if (!allowedHost(initial)) return;
        UI.post(() -> {
            if (activity.isFinishing() || activity.isDestroyed()) return;
            if (active != null) active.dismiss();
            Dialog dialog = new Dialog(activity, android.R.style.Theme_Material_NoActionBar);
            active = dialog;

            FrameLayout root = new FrameLayout(activity);
            root.setBackgroundColor(Color.BLACK);
            LinearLayout content = new LinearLayout(activity);
            content.setOrientation(LinearLayout.VERTICAL);
            root.addView(content, new FrameLayout.LayoutParams(-1, -1));

            WebView web = new WebView(activity);
            WebSettings settings = web.getSettings();
            settings.setJavaScriptEnabled(true);
            settings.setDomStorageEnabled(true);
            settings.setDatabaseEnabled(true);
            settings.setAllowFileAccess(false);
            settings.setAllowContentAccess(false);
            settings.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
            settings.setSupportMultipleWindows(false);
            settings.setMediaPlaybackRequiresUserGesture(false);
            String ua = settings.getUserAgentString();
            if (ua != null) {
                ua = ua.replace("; wv)", ")").replace("Version/4.0 ", "");
                settings.setUserAgentString(ua);
            }
            CookieManager cookies = CookieManager.getInstance();
            cookies.setAcceptCookie(true);
            cookies.setAcceptThirdPartyCookies(web, true);

            LinearLayout bar = new LinearLayout(activity);
            bar.setBackgroundColor(Color.parseColor("#0A131A"));
            Button back = new Button(activity);
            back.setText("Back");
            Button forward = new Button(activity);
            forward.setText("Forward");
            Button home = new Button(activity);
            home.setText("Home");
            Button reload = new Button(activity);
            reload.setText("Reload");
            Button exit = new Button(activity);
            exit.setText("Close");
            TextView status = new TextView(activity);
            status.setText("YouTube");
            status.setTextColor(Color.parseColor("#B8D4E3"));
            status.setPadding(16, 0, 16, 0);
            status.setSingleLine(true);
            bar.addView(back);
            bar.addView(forward);
            bar.addView(home);
            bar.addView(reload);
            bar.addView(status, new LinearLayout.LayoutParams(0, -2, 1));
            bar.addView(exit);
            content.addView(bar);
            content.addView(web, new LinearLayout.LayoutParams(-1, 0, 1));

            back.setOnClickListener(v -> { if (web.canGoBack()) web.goBack(); else dialog.dismiss(); });
            forward.setOnClickListener(v -> { if (web.canGoForward()) web.goForward(); });
            home.setOnClickListener(v -> web.loadUrl("https://www.youtube.com/"));
            reload.setOnClickListener(v -> web.reload());
            exit.setOnClickListener(v -> dialog.dismiss());

            web.setWebViewClient(new WebViewClient() {
                @Override public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
                    if (!request.isForMainFrame() || allowedHost(request.getUrl())) return false;
                    status.setText("External link blocked in YouTube view.");
                    return true;
                }
                @Override public void onPageFinished(WebView view, String url) {
                    CookieManager.getInstance().flush();
                    String title = view.getTitle();
                    if (title != null && !title.trim().isEmpty()) status.setText(title.trim());
                }
                @Override public void onReceivedError(WebView view, WebResourceRequest request, WebResourceError error) {
                    if (request.isForMainFrame()) status.setText("Could not load YouTube page.");
                }
            });

            class BrowserChrome extends WebChromeClient {
                private View fullscreen;
                private CustomViewCallback callback;
                @Override public void onShowCustomView(View view, CustomViewCallback next) {
                    if (fullscreen != null) { next.onCustomViewHidden(); return; }
                    fullscreen = view;
                    callback = next;
                    bar.setVisibility(View.GONE);
                    web.setVisibility(View.GONE);
                    content.addView(view, new LinearLayout.LayoutParams(-1, 0, 1));
                }
                @Override public void onHideCustomView() {
                    if (fullscreen == null) return;
                    content.removeView(fullscreen);
                    fullscreen = null;
                    bar.setVisibility(View.VISIBLE);
                    web.setVisibility(View.VISIBLE);
                    CustomViewCallback previous = callback;
                    callback = null;
                    if (previous != null) previous.onCustomViewHidden();
                }
                boolean handleBack() {
                    if (fullscreen != null) { onHideCustomView(); return true; }
                    if (web.canGoBack()) { web.goBack(); return true; }
                    return false;
                }
            }
            BrowserChrome chrome = new BrowserChrome();
            web.setWebChromeClient(chrome);

            dialog.setContentView(root);
            dialog.setOnKeyListener((unused, key, event) ->
                key == KeyEvent.KEYCODE_BACK && event.getAction() == KeyEvent.ACTION_UP && chrome.handleBack());

            Window window = dialog.getWindow();
            if (window != null) {
                window.clearFlags(WindowManager.LayoutParams.FLAG_FULLSCREEN |
                    WindowManager.LayoutParams.FLAG_LAYOUT_NO_LIMITS);
                window.getDecorView().setSystemUiVisibility(0);
                if (Build.VERSION.SDK_INT >= 30) {
                    window.setDecorFitsSystemWindows(false);
                    root.setOnApplyWindowInsetsListener((view, insets) -> {
                        android.graphics.Insets safe = insets.getInsetsIgnoringVisibility(
                            WindowInsets.Type.systemBars() | WindowInsets.Type.displayCutout());
                        view.setPadding(safe.left, safe.top, safe.right, safe.bottom);
                        return WindowInsets.CONSUMED;
                    });
                } else {
                    root.setFitsSystemWindows(true);
                }
            }
            dialog.setOnDismissListener(unused -> {
                chrome.onHideCustomView();
                CookieManager.getInstance().flush();
                web.stopLoading();
                ((ViewGroup) web.getParent()).removeView(web);
                web.destroy();
                if (active == dialog) active = null;
            });
            dialog.show();
            root.requestApplyInsets();
            web.loadUrl(address);
        });
    }
}
