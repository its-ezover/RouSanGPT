package com.ezover.rousangpt;

import android.Manifest;
import android.annotation.SuppressLint;
import android.app.Activity;
import android.content.ActivityNotFoundException;
import android.content.ClipData;
import android.content.ClipboardManager;
import android.content.Intent;
import android.content.pm.ApplicationInfo;
import android.content.pm.PackageManager;
import android.content.res.ColorStateList;
import android.graphics.Color;
import android.graphics.Insets;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.util.Log;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.view.WindowInsets;
import android.view.WindowInsetsController;
import android.view.WindowManager;
import android.webkit.ConsoleMessage;
import android.webkit.CookieManager;
import android.webkit.JavascriptInterface;
import android.webkit.PermissionRequest;
import android.webkit.RenderProcessGoneDetail;
import android.webkit.ValueCallback;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceRequest;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.Button;
import android.widget.FrameLayout;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.ProgressBar;
import android.widget.TextView;
import android.widget.Toast;
import android.window.OnBackInvokedDispatcher;

import com.chaquo.python.Python;
import com.chaquo.python.android.AndroidPlatform;

import java.io.InputStream;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;

/**
 * The window of RouSanGPT on a phone. The app itself is the same as on a computer: a small server in Python, and a page.
 * This class starts the server, shows its page, and does what a page alone can't do on a phone: the back button, the
 * microphone, choosing and saving files, full screen, and web links.
 */
public class MainActivity extends Activity {
    private static final String TAG = "RouSanGPT";
    private static final int CHOOSE = 1, SAVE = 2, MICROPHONE = 3;

    /** The address of the page, with its password. One server for the whole app, also when Android makes this window again. */
    private static volatile String server;
    private static final Object STARTING = new Object();

    private FrameLayout root;
    private WebView web;
    private LinearLayout waiting;
    private View fullScreen;
    private WebChromeClient.CustomViewCallback leaveFullScreen;
    private ValueCallback<Uri[]> chosen;
    private PermissionRequest microphone;
    private String toSave;

    @Override
    protected void onCreate(Bundle state) {
        super.onCreate(state);
        root = new FrameLayout(this);
        setContentView(root);
        if (Build.VERSION.SDK_INT >= 30) {                 // the page stays between the bars, and above the keyboard
            getWindow().setDecorFitsSystemWindows(false);
            root.setOnApplyWindowInsetsListener((view, all) -> {
                Insets in = all.getInsets(WindowInsets.Type.systemBars() | WindowInsets.Type.displayCutout() | WindowInsets.Type.ime());
                view.setPadding(in.left, in.top, in.right, in.bottom);
                return WindowInsets.CONSUMED;
            });
        }
        if (Build.VERSION.SDK_INT >= 33) {
            getOnBackInvokedDispatcher().registerOnBackInvokedCallback(OnBackInvokedDispatcher.PRIORITY_DEFAULT, this::back);
        }
        showWaiting();
        new Thread(this::startServer, "start").start();
    }

    // ---------- starting ----------

    private void startServer() {
        try {
            synchronized (STARTING) {
                if (server == null) {
                    if (!Python.isStarted()) {
                        Python.start(new AndroidPlatform(getApplicationContext()));
                    }
                    server = Python.getInstance().getModule("phone_start").callAttr("start", new Phone(this)).toString();
                }
            }
            runOnUiThread(this::showPage);
        } catch (Throwable e) {
            Log.e(TAG, "RouSanGPT could not start", e);
            runOnUiThread(() -> showProblem(e));
        }
    }

    private int color(int id) {
        return getResources().getColor(id, getTheme());
    }

    private int dp(int size) {
        return Math.round(size * getResources().getDisplayMetrics().density);
    }

    private void showWaiting() {
        waiting = new LinearLayout(this);
        waiting.setOrientation(LinearLayout.VERTICAL);
        waiting.setGravity(Gravity.CENTER);
        waiting.setPadding(dp(28), dp(28), dp(28), dp(28));
        waiting.setBackgroundColor(color(R.color.back));
        ImageView logo = new ImageView(this);
        logo.setImageResource(R.mipmap.ic_mark);
        logo.setImageTintList(ColorStateList.valueOf(color(R.color.accent)));
        waiting.addView(logo, new LinearLayout.LayoutParams(dp(180), dp(180)));
        waiting.addView(new ProgressBar(this), new LinearLayout.LayoutParams(dp(36), dp(36)));
        waiting.addView(words("Starting RouSanGPT. The first time takes a little longer.", 15));
        root.addView(waiting);
    }

    private TextView words(String text, int size) {
        TextView view = new TextView(this);
        view.setText(text);
        view.setTextSize(size);
        view.setGravity(Gravity.CENTER);
        view.setPadding(0, dp(18), 0, dp(6));
        view.setTextColor(color(R.color.words));
        return view;
    }

    private void showProblem(Throwable e) {
        waiting.removeAllViews();
        waiting.addView(words("RouSanGPT could not start.", 20));
        waiting.addView(words(String.valueOf(e.getMessage()), 14));
        Button copy = new Button(this);
        copy.setText("Copy the details");
        copy.setOnClickListener(v -> {
            getSystemService(ClipboardManager.class).setPrimaryClip(ClipData.newPlainText("RouSanGPT", Phone.about() + "\n" + Log.getStackTraceString(e)));
            say("Copied.");
        });
        waiting.addView(copy, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT));
    }

    private void say(String text) {
        Toast.makeText(this, text, Toast.LENGTH_LONG).show();
    }

    // ---------- the page ----------

    private static String address() {
        return server.substring(0, server.indexOf(' '));
    }

    private static String cookie() {
        return "rousangpt=" + server.substring(server.indexOf(' ') + 1);
    }

    private static boolean ours(Uri url) {
        return (url + "/").startsWith(address());
    }

    @SuppressLint({"SetJavaScriptEnabled", "JavascriptInterface"})
    private void showPage() {
        if (isDestroyed()) {
            return;
        }
        WebView.setWebContentsDebuggingEnabled(isTestBuild());
        web = new WebView(this);
        web.setBackgroundColor(color(R.color.back));
        WebSettings settings = web.getSettings();
        settings.setJavaScriptEnabled(true);
        settings.setDomStorageEnabled(true);
        settings.setMediaPlaybackRequiresUserGesture(false);
        settings.setAllowFileAccess(false);
        settings.setAllowContentAccess(false);
        web.addJavascriptInterface(new Bridge(), "AndroidApp");      // only our own page is ever shown here (see stay)
        web.setWebViewClient(new Pages());
        web.setWebChromeClient(new Wishes());
        web.setDownloadListener((url, agent, disposition, type, length) -> save(url, type));
        CookieManager cookies = CookieManager.getInstance();
        cookies.setAcceptCookie(true);
        cookies.setCookie(address(), cookie() + "; Path=/; HttpOnly; SameSite=Strict",
                done -> web.loadUrl(address()));
        root.addView(web, 0, new FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));
    }

    /** A web link opens in the browser. Returns false for the app's own pages: these stay here. */
    private boolean leave(Uri url) {
        if (ours(url)) {
            return false;
        }
        try {
            startActivity(new Intent(Intent.ACTION_VIEW, url).addCategory(Intent.CATEGORY_BROWSABLE));
        } catch (ActivityNotFoundException e) {
            say("There is no app that can open this link.");
        }
        return true;
    }

    private class Pages extends WebViewClient {
        @Override
        public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
            return leave(request.getUrl());
        }

        @Override
        public void onPageFinished(WebView view, String url) {
            if (waiting != null) {
                root.removeView(waiting);
                waiting = null;
            }
            Log.i(TAG, "page shown: " + url);
            if (isTestBuild() && getIntent().getBooleanExtra("check", false)) {
                getIntent().removeExtra("check");
                checkYourself();
            }
        }

        @Override
        public boolean onRenderProcessGone(WebView view, RenderProcessGoneDetail detail) {
            Log.e(TAG, "the page was closed by Android");              // mostly because the phone needed its memory
            root.removeView(view);
            view.destroy();
            web = null;
            showWaiting();
            showPage();
            return true;
        }
    }

    private boolean isTestBuild() {
        return (getApplicationInfo().flags & ApplicationInfo.FLAG_DEBUGGABLE) != 0;
    }

    /** GitHub starts the app like this in an emulator (phone/phone_check.py). The results are in the log. */
    private void checkYourself() {
        new Thread(() -> {
            String script = Python.getInstance().getModule("phone_check").callAttr("run", server).toString();
            runOnUiThread(() -> web.evaluateJavascript(script, null));
        }, "check").start();
    }

    /** What the page can tell the window (web/phone.js). */
    public class Bridge {
        /** While a lesson plays, the screen does not go dark. */
        @JavascriptInterface
        public void awake(boolean on) {
            runOnUiThread(() -> {
                if (on) {
                    getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
                } else {
                    getWindow().clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
                }
            });
        }

        /** The colour behind the clock and the battery, like the page itself. */
        @JavascriptInterface
        public void look(String back, boolean dark) {
            int color;
            try {
                color = Color.parseColor(back);
            } catch (IllegalArgumentException e) {
                return;
            }
            runOnUiThread(() -> {
                root.setBackgroundColor(color);
                if (web != null) {
                    web.setBackgroundColor(color);
                }
                if (Build.VERSION.SDK_INT >= 30) {
                    int light = WindowInsetsController.APPEARANCE_LIGHT_STATUS_BARS | WindowInsetsController.APPEARANCE_LIGHT_NAVIGATION_BARS;
                    WindowInsetsController bars = getWindow().getInsetsController();
                    if (bars != null) {
                        bars.setSystemBarsAppearance(dark ? 0 : light, light);
                    }
                    getWindow().setStatusBarColor(Color.TRANSPARENT);
                    getWindow().setNavigationBarColor(Color.TRANSPARENT);
                } else {
                    getWindow().setStatusBarColor(color);
                    getWindow().getDecorView().setSystemUiVisibility(dark ? 0 : View.SYSTEM_UI_FLAG_LIGHT_STATUS_BAR);
                }
            });
        }
    }

    // ---------- the back button ----------

    @Override
    public void onBackPressed() {                                       // up to Android 12
        back();
    }

    /** The page closes what is open on it (web/phone.js). When nothing is open, the app goes to the background. */
    private void back() {
        if (fullScreen != null) {
            leaveFullScreen.onCustomViewHidden();
        } else if (web == null) {
            moveTaskToBack(true);
        } else {
            web.evaluateJavascript("window.phoneBack ? phoneBack() : false", closed -> {
                if (!"true".equals(closed)) {
                    moveTaskToBack(true);
                }
            });
        }
    }

    // ---------- microphone, files, full screen ----------

    private class Wishes extends WebChromeClient {
        @Override
        public void onPermissionRequest(PermissionRequest request) {
            runOnUiThread(() -> {
                boolean sound = false;
                for (String what : request.getResources()) {
                    sound |= PermissionRequest.RESOURCE_AUDIO_CAPTURE.equals(what);
                }
                if (!sound || !ours(request.getOrigin())) {
                    request.deny();
                } else if (checkSelfPermission(Manifest.permission.RECORD_AUDIO) == PackageManager.PERMISSION_GRANTED) {
                    request.grant(new String[]{PermissionRequest.RESOURCE_AUDIO_CAPTURE});
                } else {
                    microphone = request;
                    requestPermissions(new String[]{Manifest.permission.RECORD_AUDIO}, MICROPHONE);
                }
            });
        }

        @Override
        public boolean onShowFileChooser(WebView view, ValueCallback<Uri[]> answer, FileChooserParams wish) {
            if (chosen != null) {
                chosen.onReceiveValue(null);
            }
            chosen = answer;
            // (not wish.createIntent(): it takes ".pdf" from the page as a type, and no app knows that type)
            Intent intent = new Intent(Intent.ACTION_OPEN_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType("*/*")
                    .putExtra(Intent.EXTRA_MIME_TYPES, new String[]{"application/pdf", "text/*", "application/vnd.ms-powerpoint",
                            "application/vnd.openxmlformats-officedocument.presentationml.presentation", "application/octet-stream"})
                    .putExtra(Intent.EXTRA_ALLOW_MULTIPLE, wish.getMode() == FileChooserParams.MODE_OPEN_MULTIPLE);
            try {
                startActivityForResult(intent, CHOOSE);
            } catch (ActivityNotFoundException e) {
                chosen = null;
                say("There is no app to choose files with.");
                return false;
            }
            return true;
        }

        @Override
        public void onShowCustomView(View view, CustomViewCallback callback) {
            if (fullScreen != null) {
                callback.onCustomViewHidden();
                return;
            }
            fullScreen = view;
            leaveFullScreen = callback;
            view.setBackgroundColor(Color.BLACK);
            root.addView(view, new FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));
            bars(false);
        }

        @Override
        public void onHideCustomView() {
            if (fullScreen == null) {
                return;
            }
            root.removeView(fullScreen);
            fullScreen = null;
            leaveFullScreen = null;
            bars(true);
        }

        @Override
        public boolean onConsoleMessage(ConsoleMessage message) {
            Log.println(message.messageLevel() == ConsoleMessage.MessageLevel.ERROR ? Log.ERROR : Log.INFO, TAG,
                    "page: " + message.message() + " (" + message.sourceId() + ":" + message.lineNumber() + ")");
            return true;
        }
    }

    private void bars(boolean shown) {
        if (Build.VERSION.SDK_INT >= 30) {
            WindowInsetsController bars = getWindow().getInsetsController();
            if (bars == null) {
                return;
            }
            bars.setSystemBarsBehavior(WindowInsetsController.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE);
            if (shown) {
                bars.show(WindowInsets.Type.systemBars());
            } else {
                bars.hide(WindowInsets.Type.systemBars());
            }
        } else {
            View window = getWindow().getDecorView();
            int hidden = View.SYSTEM_UI_FLAG_FULLSCREEN | View.SYSTEM_UI_FLAG_HIDE_NAVIGATION | View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY;
            window.setSystemUiVisibility(shown ? window.getSystemUiVisibility() & ~hidden : window.getSystemUiVisibility() | hidden);
        }
    }

    @Override
    public void onRequestPermissionsResult(int code, String[] names, int[] answers) {
        if (code != MICROPHONE || microphone == null) {
            return;
        }
        if (answers.length > 0 && answers[0] == PackageManager.PERMISSION_GRANTED) {
            microphone.grant(new String[]{PermissionRequest.RESOURCE_AUDIO_CAPTURE});
        } else {
            microphone.deny();
            say("To speak your questions, allow the microphone: Settings > Apps > RouSanGPT > Permissions.");
        }
        microphone = null;
    }

    /** The student saves a file of the app: he chooses where, and it is copied there. */
    private void save(String url, String type) {
        if (!ours(Uri.parse(url))) {
            leave(Uri.parse(url));
            return;
        }
        toSave = url;
        String name = Uri.parse(url).getLastPathSegment();
        try {
            startActivityForResult(new Intent(Intent.ACTION_CREATE_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE)
                    .setType(type == null || type.isEmpty() ? "application/octet-stream" : type)
                    .putExtra(Intent.EXTRA_TITLE, name == null ? "RouSanGPT" : name), SAVE);
        } catch (ActivityNotFoundException e) {
            say("There is no app to save files with.");
        }
    }

    @Override
    protected void onActivityResult(int code, int result, Intent data) {
        if (code == CHOOSE && chosen != null) {
            Uri[] files = null;
            if (result == RESULT_OK && data != null && data.getClipData() != null) {
                files = new Uri[data.getClipData().getItemCount()];
                for (int i = 0; i < files.length; i++) {
                    files[i] = data.getClipData().getItemAt(i).getUri();
                }
            } else if (result == RESULT_OK && data != null && data.getData() != null) {
                files = new Uri[]{data.getData()};
            }
            chosen.onReceiveValue(files);
            chosen = null;
        } else if (code == SAVE && result == RESULT_OK && data != null && data.getData() != null && toSave != null) {
            copy(toSave, data.getData());
        }
    }

    private void copy(String url, Uri to) {
        new Thread(() -> {
            String said = "Saved.";
            try {
                HttpURLConnection from = (HttpURLConnection) new URL(url).openConnection();
                from.setRequestProperty("Cookie", cookie());
                try (InputStream in = from.getInputStream(); OutputStream out = getContentResolver().openOutputStream(to)) {
                    byte[] some = new byte[1 << 16];
                    for (int n; (n = in.read(some)) > 0; ) {
                        out.write(some, 0, n);
                    }
                }
            } catch (Exception e) {
                Log.e(TAG, "saving failed", e);
                said = "The file could not be saved.";
            }
            String text = said;
            runOnUiThread(() -> say(text));
        }, "save").start();
    }

    @Override
    protected void onDestroy() {
        if (web != null) {
            root.removeView(web);
            web.destroy();
            web = null;
        }
        super.onDestroy();
    }
}
