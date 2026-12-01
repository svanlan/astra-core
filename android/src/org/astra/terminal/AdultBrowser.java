package org.astra.terminal;

import android.app.Activity;
import android.app.Dialog;
import android.content.Context;
import android.graphics.Color;
import android.net.Uri;
import android.os.Build;
import android.os.Handler;
import android.os.Looper;
import android.view.View;
import android.view.ViewGroup;
import android.view.Window;
import android.view.WindowInsets;
import android.view.WindowManager;
import android.view.KeyEvent;
import android.webkit.CookieManager;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceError;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.Button;
import android.widget.FrameLayout;
import android.widget.LinearLayout;
import android.widget.TextView;

public final class AdultBrowser {
    private static final Handler UI = new Handler(Looper.getMainLooper());
    private static Dialog active;

    private AdultBrowser() {}

    public static void close() {
        UI.post(() -> { if (active != null) active.dismiss(); });
    }

    private static String baseHost(String host) {
        if (host == null) return "";
        return host.toLowerCase(java.util.Locale.ROOT).replaceFirst("^www\\.", "");
    }

    public static void open(Context context, String address) {
        if (!(context instanceof Activity)) return;
        Activity activity = (Activity) context;
        Uri initial = Uri.parse(address);
        String host = baseHost(initial.getHost());
        if (!"https".equals(initial.getScheme()) || host.isEmpty() || initial.getUserInfo() != null ||
                (initial.getPort() != -1 && initial.getPort() != 443)) return;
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
            settings.setAllowFileAccess(false);
            settings.setAllowContentAccess(false);
            settings.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
            settings.setSupportMultipleWindows(false);
            settings.setMediaPlaybackRequiresUserGesture(true);
            CookieManager.getInstance().setAcceptThirdPartyCookies(web, true);

            LinearLayout bar = new LinearLayout(activity);
            Button back = new Button(activity);
            back.setText("Back");
            Button forward = new Button(activity);
            forward.setText("Forward");
            Button reload = new Button(activity);
            reload.setText("Reload");
            Button exit = new Button(activity);
            exit.setText("Close");
            TextView status = new TextView(activity);
            status.setText(host);
            status.setContentDescription("Website status");
            bar.addView(back);
            bar.addView(forward);
            bar.addView(reload);
            bar.addView(status, new LinearLayout.LayoutParams(0, -2, 1));
            bar.addView(exit);
            content.addView(bar);
            content.addView(web, new LinearLayout.LayoutParams(-1, 0, 1));
            back.setOnClickListener(v -> { if (web.canGoBack()) web.goBack(); else dialog.dismiss(); });
            forward.setOnClickListener(v -> { if (web.canGoForward()) web.goForward(); });
            reload.setOnClickListener(v -> web.reload());
            exit.setOnClickListener(v -> dialog.dismiss());

            web.setWebViewClient(new WebViewClient() {
                private boolean allowed(Uri url) {
                    return "https".equals(url.getScheme()) && host.equals(baseHost(url.getHost())) &&
                        url.getUserInfo() == null && (url.getPort() == -1 || url.getPort() == 443);
                }
                @Override public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
                    if (!request.isForMainFrame() || allowed(request.getUrl())) return false;
                    status.setText("Navigation blocked. Close and choose Open in browser if needed.");
                    return true;
                }
                @Override public WebResourceResponse shouldInterceptRequest(WebView view, WebResourceRequest request) {
                    if (!request.isForMainFrame() || allowed(request.getUrl())) return null;
                    UI.post(() -> status.setText("Navigation blocked. Use the listed website or its browser fallback."));
                    return new WebResourceResponse("text/plain", "UTF-8", 403, "Blocked",
                        java.util.Collections.emptyMap(), new java.io.ByteArrayInputStream(new byte[0]));
                }
                @Override public void onPageStarted(WebView view, String address, android.graphics.Bitmap icon) {
                    if (!allowed(Uri.parse(address))) {
                        view.stopLoading();
                        status.setText("Navigation blocked. Use the listed website or its browser fallback.");
                    }
                }
                @Override public void onReceivedError(WebView view, WebResourceRequest request, WebResourceError error) {
                    if (request.isForMainFrame())
                        status.setText("Website unavailable here. Close and choose Open in browser.");
                }
            });
            class BrowserChrome extends WebChromeClient {
                private View fullscreen;
                private CustomViewCallback callback;
                @Override public void onShowCustomView(View view, CustomViewCallback next) {
                    if (fullscreen != null) { next.onCustomViewHidden(); return; }
                    fullscreen = view;
                    callback = next;
                    web.setVisibility(View.GONE);
                    content.addView(view, new LinearLayout.LayoutParams(-1, 0, 1));
                }
                @Override public void onHideCustomView() {
                    if (fullscreen == null) return;
                    content.removeView(fullscreen);
                    fullscreen = null;
                    web.setVisibility(View.VISIBLE);
                    CustomViewCallback previous = callback;
                    callback = null;
                    previous.onCustomViewHidden();
                }
                boolean exitFullscreen() {
                    if (fullscreen == null) return false;
                    onHideCustomView();
                    return true;
                }
            }
            BrowserChrome chrome = new BrowserChrome();
            web.setWebChromeClient(chrome);
            dialog.setContentView(root);
            dialog.setOnKeyListener((unused, key, event) ->
                key == KeyEvent.KEYCODE_BACK && event.getAction() == KeyEvent.ACTION_UP &&
                    chrome.exitFullscreen());
            Window window = dialog.getWindow();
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
            dialog.setOnDismissListener(unused -> {
                chrome.onHideCustomView();
                web.stopLoading();
                web.clearHistory();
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
