package org.astra.credentialtests;

import android.app.Activity;
import android.app.Instrumentation;
import android.content.Context;
import android.content.ContextWrapper;
import android.os.Bundle;
import android.util.Base64;
import java.io.File;
import java.nio.file.Files;
import java.nio.charset.StandardCharsets;
import java.security.KeyStore;
import java.security.MessageDigest;
import java.util.Arrays;
import org.json.JSONObject;
import org.astra.terminal.CoreTokenStore;

/** Runs in its own UID/Keystore/storage. Never accesses the installed ASTRA app. */
public final class CredentialTests extends Instrumentation {
    private static final String A = "http://credential-test.invalid:8765";
    private static final String B = "http://other-test.invalid:8765";
    private static final String TOKEN = "synthetic-test-token-only";
    private String phase;

    @Override public void onCreate(Bundle arguments) {
        super.onCreate(arguments);
        phase = arguments.getString("phase", "regression");
        start();
    }
    private static void check(boolean value, String description) {
        if (!value) throw new AssertionError(description);
    }
    private JSONObject restore(Context context, String origin) throws Exception {
        return new JSONObject(CoreTokenStore.restore(context, origin));
    }
    private File file(Context context, String origin) throws Exception {
        byte[] hash = MessageDigest.getInstance("SHA-256").digest(origin.getBytes(StandardCharsets.UTF_8));
        return new File(context.getNoBackupFilesDir(), "core-token-" + Base64.encodeToString(hash,
                Base64.URL_SAFE | Base64.NO_WRAP | Base64.NO_PADDING));
    }
    private void restored(Context context) throws Exception {
        JSONObject result = restore(context, A);
        check("restored".equals(result.getString("status")), "restore status");
        check(TOKEN.equals(result.getString("token")), "restored value");
    }
    @Override public void onStart() {
        Bundle result = new Bundle();
        try {
            Context context = getTargetContext();
            if ("seed".equals(phase)) {
                check(CoreTokenStore.save(context, A, TOKEN), "secure save");
                restored(context);
            } else if ("restore".equals(phase)) {
                restored(context);
            } else {
                check(CoreTokenStore.forget(context, A), "forget");
                check("missing".equals(restore(context, A).getString("status")), "missing");
                check(CoreTokenStore.save(context, A, TOKEN), "save");
                restored(context);
                byte[] first = Files.readAllBytes(file(context, A).toPath());
                check(!new String(first, StandardCharsets.UTF_8).contains(TOKEN), "ciphertext only");
                check(CoreTokenStore.save(context, A, TOKEN), "second save");
                check(!Arrays.equals(first, Files.readAllBytes(file(context, A).toPath())), "random nonce");
                check(CoreTokenStore.forget(context, B), "forget other origin");
                check("missing".equals(restore(context, B).getString("status")), "URL isolation");
                Files.copy(file(context, A).toPath(), file(context, B).toPath());
                check("invalidated".equals(restore(context, B).getString("status")), "AAD binding");
                restored(context);
                File blocked = new File(context.getNoBackupFilesDir(), "blocked");
                blocked.createNewFile();
                Context unavailable = new ContextWrapper(context) {
                    @Override public File getNoBackupFilesDir() { return blocked; }
                };
                check(!CoreTokenStore.save(unavailable, A, TOKEN), "I/O save failure");
                check("unavailable".equals(restore(unavailable, A).getString("status")), "I/O restore failure");
                restored(context); // Existing credential survives failure.
                File base = file(context, A);
                Files.copy(base.toPath(), new File(base.getPath() + ".bak").toPath());
                Files.write(base.toPath(), new byte[]{0});
                restored(context); // AtomicFile recovers a pre-API-30 interrupted write.
                byte[] tampered = Files.readAllBytes(base.toPath());
                tampered[tampered.length - 1] ^= 1;
                Files.write(base.toPath(), tampered);
                check("invalidated".equals(restore(context, A).getString("status")), "corruption feedback");
                check(CoreTokenStore.save(context, A, TOKEN), "replace corrupt record");
                KeyStore keys = KeyStore.getInstance("AndroidKeyStore");
                keys.load(null);
                keys.deleteEntry("astra-core-bearer-v1"); // This test APK's UID only.
                check("invalidated".equals(restore(context, A).getString("status")), "missing key feedback");
                check(CoreTokenStore.save(context, A, TOKEN), "replacement key");
                restored(context);
                check(CoreTokenStore.forget(context, A), "explicit forget");
                check("missing".equals(restore(context, A).getString("status")), "forgotten persistently");
                CoreTokenStore.forget(context, B);
            }
            result.putString("summary", "PASS: " + phase);
            finish(Activity.RESULT_OK, result);
        } catch (Throwable error) {
            // Do not print exceptions/results that might ever contain credential material.
            result.putString("summary", "FAIL: " + phase + " (" + error.getClass().getSimpleName() + ")");
            if (error instanceof AssertionError) result.putString("check", error.getMessage());
            finish(Activity.RESULT_CANCELED, result);
        }
    }
}
