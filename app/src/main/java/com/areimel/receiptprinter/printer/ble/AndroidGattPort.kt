package com.areimel.receiptprinter.printer.ble

import android.annotation.SuppressLint
import android.bluetooth.BluetoothDevice
import android.bluetooth.BluetoothGatt
import android.bluetooth.BluetoothGattCharacteristic
import android.bluetooth.BluetoothGattDescriptor
import android.bluetooth.BluetoothGattService
import android.bluetooth.BluetoothStatusCodes
import android.content.Context
import android.os.Build
import android.util.Log
import com.areimel.receiptprinter.printer.PrinterException
import java.util.UUID
import kotlinx.coroutines.NonCancellable
import kotlinx.coroutines.delay
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import kotlinx.coroutines.withContext
import kotlinx.coroutines.withTimeoutOrNull

/**
 * A [GattPort] over a real [BluetoothGatt]. GATT operations run one at a time (Android drops or
 * refuses overlapping ones): each waits for its callback, with a timeout, before the next starts.
 * Timeouts use [withTimeoutOrNull] so they surface as [PrinterException], never as cancellation.
 * Callers check permissions first (see [BlePermissions.requireAdapter]).
 */
@SuppressLint("MissingPermission")
internal class AndroidGattPort private constructor(
    private val gatt: BluetoothGatt,
    private val events: GattEvents,
) : GattPort {
    private val ops = Mutex()
    private lateinit var writeCharacteristic: BluetoothGattCharacteristic
    @Volatile private var closed = false

    override var maxWriteSize: Int = FALLBACK_WRITE_SIZE
        private set

    override fun setListener(listener: GattPort.Listener?) {
        events.listener = listener
        if (listener != null && events.lost) listener.onDisconnected()
    }

    override suspend fun write(chunk: ByteArray) {
        ops.withLock {
            if (closed || events.lost) throw PrinterException(BleText.LOST)
            val result = events.expect(GattEvents.Op.Write)
            try {
                startWrite(chunk)
                val status = withTimeoutOrNull(WRITE_TIMEOUT_MS) { result.await() }
                    ?: throw PrinterException(BleText.STOPPED)
                if (status != BluetoothGatt.GATT_SUCCESS) throw PrinterException(BleText.STOPPED)
            } finally {
                events.clear(result)
            }
            Unit
        }
    }

    /** Starts the write, retrying briefly while the stack reports it is busy. */
    private suspend fun startWrite(chunk: ByteArray) {
        repeat(BUSY_RETRIES) {
            if (events.lost) throw PrinterException(BleText.LOST)
            if (tryWrite(chunk)) return
            delay(BUSY_RETRY_DELAY_MS)
        }
        throw PrinterException(if (events.lost) BleText.LOST else BleText.STOPPED)
    }

    @Suppress("DEPRECATION")
    private fun tryWrite(chunk: ByteArray): Boolean {
        val noResponse = BluetoothGattCharacteristic.WRITE_TYPE_NO_RESPONSE
        return if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
            gatt.writeCharacteristic(writeCharacteristic, chunk, noResponse) == BluetoothStatusCodes.SUCCESS
        } else {
            writeCharacteristic.writeType = noResponse
            writeCharacteristic.value = chunk
            gatt.writeCharacteristic(writeCharacteristic)
        }
    }

    override suspend fun close() {
        if (closed) return
        closed = true
        events.listener = null
        withContext(NonCancellable) {
            quietly { gatt.disconnect() }
            // Wait briefly for the link to drop, so the printer is free and advertising again.
            if (!events.lost) withTimeoutOrNull(DISCONNECT_WAIT_MS) { events.disconnected.await() }
            quietly { gatt.close() }
        }
    }

    /** disconnect()/close() can throw if Bluetooth was just turned off; the link is gone then. */
    private inline fun quietly(block: () -> Unit) {
        try {
            block()
        } catch (ignored: Exception) {
        }
    }

    /** Connect → discover → find the print service → MTU → notifications. */
    private suspend fun setUp() {
        withTimeoutOrNull(CONNECT_TIMEOUT_MS) { events.connected.await() }
            ?: throw PrinterException(BleText.CONNECT_FAILED)

        val discovered = runOp(GattEvents.Op.Discover, DISCOVERY_TIMEOUT_MS) { gatt.discoverServices() }
        if (discovered != BluetoothGatt.GATT_SUCCESS) throw PrinterException(BleText.CONNECT_FAILED)

        val service = gatt.getService(UUID.fromString(X6hGatt.SERVICE))
            ?: throw PrinterException(BleText.NOT_X6H)
        writeCharacteristic = service.getCharacteristic(UUID.fromString(X6hGatt.WRITE))
            ?: throw PrinterException(BleText.NOT_X6H)

        runOp(GattEvents.Op.Mtu, OP_TIMEOUT_MS) { gatt.requestMtu(REQUESTED_MTU) }
        val mtu = events.mtu
        maxWriteSize = if (mtu > GattEvents.DEFAULT_MTU) {
            (mtu - ATT_OVERHEAD).coerceIn(FALLBACK_WRITE_SIZE, MAX_WRITE_SIZE)
        } else {
            FALLBACK_WRITE_SIZE
        }

        enableNotifications(service)
    }

    /**
     * Turns on buffer-status notifications. Not fatal when it fails: the print still goes, only
     * without pausing on buffer-full, so it is logged rather than thrown.
     */
    private suspend fun enableNotifications(service: BluetoothGattService) {
        val notify = service.getCharacteristic(UUID.fromString(X6hGatt.NOTIFY))
        if (notify == null || !gatt.setCharacteristicNotification(notify, true)) {
            Log.w(TAG, "Printer notifications unavailable; printing without flow control")
            return
        }
        val cccd = notify.getDescriptor(UUID.fromString(X6hGatt.CCCD)) ?: return
        val value = if (notify.properties and BluetoothGattCharacteristic.PROPERTY_NOTIFY != 0) {
            BluetoothGattDescriptor.ENABLE_NOTIFICATION_VALUE
        } else {
            BluetoothGattDescriptor.ENABLE_INDICATION_VALUE
        }
        val status = runOp(GattEvents.Op.Descriptor, OP_TIMEOUT_MS) { writeDescriptor(cccd, value) }
        if (status != BluetoothGatt.GATT_SUCCESS) {
            Log.w(TAG, "Enabling printer notifications failed (status $status)")
        }
    }

    @Suppress("DEPRECATION")
    private fun writeDescriptor(descriptor: BluetoothGattDescriptor, value: ByteArray): Boolean =
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
            gatt.writeDescriptor(descriptor, value) == BluetoothStatusCodes.SUCCESS
        } else {
            descriptor.value = value
            gatt.writeDescriptor(descriptor)
        }

    /**
     * Runs one GATT operation and returns its callback status, or null when it could not start or
     * timed out. Throws [PrinterException] when the connection drops meanwhile.
     */
    private suspend fun runOp(op: GattEvents.Op, timeoutMs: Long, start: () -> Boolean): Int? =
        ops.withLock {
            val result = events.expect(op)
            try {
                if (!start()) null else withTimeoutOrNull(timeoutMs) { result.await() }
            } finally {
                events.clear(result)
            }
        }

    companion object {
        private const val TAG = "AndroidGattPort"
        private const val REQUESTED_MTU = 247
        private const val ATT_OVERHEAD = 3
        private const val MAX_WRITE_SIZE = 512
        private const val FALLBACK_WRITE_SIZE = 20
        private const val CONNECT_TIMEOUT_MS = 10_000L
        private const val DISCOVERY_TIMEOUT_MS = 10_000L
        private const val OP_TIMEOUT_MS = 3_000L
        private const val WRITE_TIMEOUT_MS = 5_000L
        private const val DISCONNECT_WAIT_MS = 1_000L
        private const val BUSY_RETRIES = 100
        private const val BUSY_RETRY_DELAY_MS = 10L

        /**
         * Connects over LE (`autoConnect = false`) and prepares the session. On any failure the
         * GATT client is closed before the exception propagates.
         */
        // The non-deprecated connectGatt(BluetoothGattConnectionSettings, ...) exists only on API 37+.
        @Suppress("DEPRECATION")
        suspend fun open(context: Context, device: BluetoothDevice): AndroidGattPort {
            val events = GattEvents()
            val gatt = device.connectGatt(context, false, events, BluetoothDevice.TRANSPORT_LE)
                ?: throw PrinterException(BleText.CONNECT_FAILED)
            val port = AndroidGattPort(gatt, events)
            try {
                port.setUp()
                return port
            } catch (e: Throwable) {
                port.close()
                throw e
            }
        }
    }
}
