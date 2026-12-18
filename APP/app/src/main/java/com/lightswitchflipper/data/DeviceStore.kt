package com.lightswitchflipper.data

import android.content.Context
import android.security.keystore.KeyGenParameterSpec
import android.security.keystore.KeyProperties
import android.util.Base64
import androidx.core.content.edit
import java.security.KeyStore
import javax.crypto.Cipher
import javax.crypto.KeyGenerator
import javax.crypto.SecretKey
import javax.crypto.spec.GCMParameterSpec

data class SavedDevice(val address: String, val name: String, val slot: Int, val key: ByteArray)

/**
 * The paired flipper and its controller key. The key is stored encrypted
 * with an AES key that lives in the Android Keystore (never leaves it), so a
 * copy of the app's files alone doesn't reveal it.
 */
class DeviceStore(context: Context) {
    private val prefs = context.getSharedPreferences("device", Context.MODE_PRIVATE)

    fun load(): SavedDevice? {
        val address = prefs.getString("address", null) ?: return null
        val wrapped = prefs.getString("key", null) ?: return null
        val key = runCatching { unwrap(Base64.decode(wrapped, Base64.NO_WRAP)) }.getOrNull()
            ?: return null
        return SavedDevice(address, prefs.getString("name", address)!!, prefs.getInt("slot", 0), key)
    }

    fun save(d: SavedDevice) {
        prefs.edit {
            putString("address", d.address)
            putString("name", d.name)
            putInt("slot", d.slot)
            putString("key", Base64.encodeToString(wrap(d.key), Base64.NO_WRAP))
        }
    }

    fun clear() {
        prefs.edit { clear() }
    }

    var logCursor: Long
        get() = prefs.getLong("logCursor", 0)
        set(v) = prefs.edit { putLong("logCursor", v) }

    private fun vaultKey(): SecretKey {
        val ks = KeyStore.getInstance("AndroidKeyStore").apply { load(null) }
        (ks.getKey(ALIAS, null) as? SecretKey)?.let { return it }
        val gen = KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES, "AndroidKeyStore")
        gen.init(
            KeyGenParameterSpec.Builder(ALIAS, KeyProperties.PURPOSE_ENCRYPT or KeyProperties.PURPOSE_DECRYPT)
                .setBlockModes(KeyProperties.BLOCK_MODE_GCM)
                .setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE)
                .build(),
        )
        return gen.generateKey()
    }

    /** iv (12) || ciphertext+tag */
    private fun wrap(plain: ByteArray): ByteArray {
        val c = Cipher.getInstance("AES/GCM/NoPadding")
        c.init(Cipher.ENCRYPT_MODE, vaultKey())
        return c.iv + c.doFinal(plain)
    }

    private fun unwrap(blob: ByteArray): ByteArray {
        val c = Cipher.getInstance("AES/GCM/NoPadding")
        c.init(Cipher.DECRYPT_MODE, vaultKey(), GCMParameterSpec(128, blob, 0, 12))
        return c.doFinal(blob, 12, blob.size - 12)
    }

    private companion object {
        const val ALIAS = "lsf-controller-key-wrap"
    }
}
