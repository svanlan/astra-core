package org.astra.terminal;

import android.content.Context;
import android.security.keystore.KeyGenParameterSpec;
import android.security.keystore.KeyProperties;
import android.security.keystore.KeyPermanentlyInvalidatedException;
import android.util.AtomicFile;
import android.util.Base64;

import java.io.File;
import java.io.FileOutputStream;
import java.io.FileNotFoundException;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.KeyStore;
import java.security.MessageDigest;
import java.security.UnrecoverableKeyException;
import java.util.Arrays;
import javax.crypto.Cipher;
import javax.crypto.BadPaddingException;
import org.json.JSONObject;
import org.json.JSONException;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

/** The app's Core bearer token is bound to its configured server and kept outside Android backup. */
public final class CoreTokenStore {
    private static final String ALIAS = "astra-core-bearer-v1";
    private static final int NONCE_LENGTH = 12;

    private CoreTokenStore() {}

    private static AtomicFile tokenFile(Context context, byte[] origin) throws GeneralSecurityException {
        byte[] digest = MessageDigest.getInstance("SHA-256").digest(origin);
        String name = Base64.encodeToString(digest, Base64.URL_SAFE | Base64.NO_WRAP | Base64.NO_PADDING);
        return new AtomicFile(new File(context.getNoBackupFilesDir(), "core-token-" + name));
    }

    private static SecretKey key(boolean create) throws GeneralSecurityException, IOException {
        KeyStore store = KeyStore.getInstance("AndroidKeyStore");
        store.load(null);
        if (store.containsAlias(ALIAS)) {
            return (SecretKey) store.getKey(ALIAS, null);
        }
        if (!create) {
            throw new UnrecoverableKeyException("Missing Android Keystore key");
        }
        KeyGenerator generator = KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES, "AndroidKeyStore");
        generator.init(new KeyGenParameterSpec.Builder(ALIAS,
                KeyProperties.PURPOSE_ENCRYPT | KeyProperties.PURPOSE_DECRYPT)
                .setBlockModes(KeyProperties.BLOCK_MODE_GCM)
                .setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE)
                .setKeySize(256)
                .build());
        return generator.generateKey();
    }

    // This result crosses JNI only. Never expose the token-bearing result to QML or logs.
    private static String result(String status, String token) {
        try {
            JSONObject result = new JSONObject();
            result.put("status", status);
            if (token != null) result.put("token", token);
            return result.toString();
        } catch (JSONException error) {
            return "{\"status\":\"unavailable\"}";
        }
    }

    public static synchronized String restore(Context context, String server) {
        byte[] origin = server.getBytes(StandardCharsets.UTF_8);
        try {
            File directory = context.getNoBackupFilesDir();
            if (!directory.isDirectory() || !directory.canRead())
                return result("unavailable", null);
            AtomicFile file = tokenFile(context, origin);
            byte[] data;
            try {
                data = file.readFully(); // Also recovers an interrupted AtomicFile write.
            } catch (FileNotFoundException error) {
                boolean exists = file.getBaseFile().exists()
                        || new File(file.getBaseFile().getPath() + ".bak").exists();
                return result(exists ? "unavailable" : "missing", null);
            }
            if (data.length < NONCE_LENGTH + 16 + 16 || data.length > NONCE_LENGTH + 256 + 16)
                return result("invalidated", null);
            Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
            cipher.init(Cipher.DECRYPT_MODE, key(false),
                    new GCMParameterSpec(128, Arrays.copyOf(data, NONCE_LENGTH)));
            cipher.updateAAD(origin);
            byte[] plaintext = cipher.doFinal(data, NONCE_LENGTH, data.length - NONCE_LENGTH);
            try {
                String token = new String(plaintext, StandardCharsets.UTF_8);
                if (!token.matches("[A-Za-z0-9._~+/-]{16,256}"))
                    return result("invalidated", null);
                return result("restored", token);
            } finally {
                Arrays.fill(plaintext, (byte) 0);
            }
        } catch (KeyPermanentlyInvalidatedException | UnrecoverableKeyException | BadPaddingException error) {
            return result("invalidated", null);
        } catch (GeneralSecurityException | IOException | RuntimeException error) {
            // Transient device/Keystore/I/O errors must never erase credentials.
            return result("unavailable", null);
        }
    }

    public static synchronized boolean forget(Context context, String server) {
        try {
            AtomicFile file = tokenFile(context, server.getBytes(StandardCharsets.UTF_8));
            file.delete();
            return !file.getBaseFile().exists()
                    && !new File(file.getBaseFile().getPath() + ".bak").exists()
                    && !new File(file.getBaseFile().getPath() + ".new").exists();
        } catch (GeneralSecurityException | RuntimeException error) {
            return false;
        }
    }

    public static synchronized boolean save(Context context, String server, String token) {
        if (!token.matches("[A-Za-z0-9._~+/-]{16,256}")) return false;
        byte[] origin = server.getBytes(StandardCharsets.UTF_8);
        try {
            Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
            try {
                cipher.init(Cipher.ENCRYPT_MODE, key(true));
            } catch (KeyPermanentlyInvalidatedException | UnrecoverableKeyException error) {
                KeyStore store = KeyStore.getInstance("AndroidKeyStore");
                store.load(null);
                store.deleteEntry(ALIAS);
                cipher.init(Cipher.ENCRYPT_MODE, key(true));
            }
            cipher.updateAAD(origin);
            byte[] nonce = cipher.getIV();
            if (nonce.length != NONCE_LENGTH) {
                return false;
            }
            byte[] data = cipher.doFinal(token.getBytes(StandardCharsets.UTF_8));
            AtomicFile file = tokenFile(context, origin);
            FileOutputStream output = file.startWrite();
            try {
                output.write(nonce);
                output.write(data);
                file.finishWrite(output);
                // Report success only after the encrypted record can actually be restored.
                return result("restored", token).equals(restore(context, server));
            } catch (IOException error) {
                file.failWrite(output);
                return false;
            }
        } catch (GeneralSecurityException | IOException | RuntimeException error) {
            return false;
        }
    }
}
