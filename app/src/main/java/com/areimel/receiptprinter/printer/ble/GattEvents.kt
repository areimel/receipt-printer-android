package com.areimel.receiptprinter.printer.ble

import android.bluetooth.BluetoothGatt
import android.bluetooth.BluetoothGattCallback
import android.bluetooth.BluetoothGattCharacteristic
import android.bluetooth.BluetoothGattDescriptor
import android.bluetooth.BluetoothProfile
import android.os.Build
import com.areimel.receiptprinter.printer.PrinterException
import java.util.UUID
import kotlinx.coroutines.CompletableDeferred

/**
 * Turns [BluetoothGattCallback] events (delivered on a Binder thread) into deferreds that
 * [AndroidGattPort] awaits. At most one GATT operation is pending at a time; a callback completes
 * it only when its kind matches, so a spontaneous event (such as the MTU change Android 14 makes
 * by itself) cannot complete the wrong operation.
 */
internal class GattEvents : BluetoothGattCallback() {
    enum class Op { Discover, Mtu, Descriptor, Write }

    private class Pending(val op: Op, val result: CompletableDeferred<Int>)

    private val notifyUuid = UUID.fromString(X6hGatt.NOTIFY)
    private val lock = Any()
    private var pending: Pending? = null

    /** Completes when connected; fails if the connection attempt ends first. */
    val connected = CompletableDeferred<Unit>()

    /** Completes once the link is down (after a drop or our own disconnect). */
    val disconnected = CompletableDeferred<Unit>()

    @Volatile var lost = false
        private set

    /** The current ATT MTU; 23 until a larger one is negotiated. */
    @Volatile var mtu = DEFAULT_MTU
        private set

    @Volatile var listener: GattPort.Listener? = null

    /** Registers [op] as the pending operation; call before starting it. */
    fun expect(op: Op): CompletableDeferred<Int> {
        val result = CompletableDeferred<Int>()
        synchronized(lock) {
            if (lost) result.completeExceptionally(PrinterException(BleText.LOST))
            pending = Pending(op, result)
        }
        return result
    }

    fun clear(result: CompletableDeferred<Int>) {
        synchronized(lock) { if (pending?.result === result) pending = null }
    }

    private fun complete(op: Op, status: Int) {
        val match = synchronized(lock) {
            pending?.takeIf { it.op == op }?.also { pending = null }
        }
        match?.result?.complete(status)
    }

    override fun onConnectionStateChange(gatt: BluetoothGatt, status: Int, newState: Int) {
        if (newState == BluetoothProfile.STATE_CONNECTED && status == BluetoothGatt.GATT_SUCCESS) {
            connected.complete(Unit)
        } else if (newState == BluetoothProfile.STATE_DISCONNECTED || status != BluetoothGatt.GATT_SUCCESS) {
            markLost()
        }
    }

    private fun markLost() {
        val failed = synchronized(lock) {
            lost = true
            pending.also { pending = null }
        }
        failed?.result?.completeExceptionally(PrinterException(BleText.LOST))
        connected.completeExceptionally(PrinterException(BleText.CONNECT_FAILED))
        disconnected.complete(Unit)
        listener?.onDisconnected()
    }

    override fun onServicesDiscovered(gatt: BluetoothGatt, status: Int) = complete(Op.Discover, status)

    override fun onMtuChanged(gatt: BluetoothGatt, mtu: Int, status: Int) {
        if (status == BluetoothGatt.GATT_SUCCESS) this.mtu = mtu
        complete(Op.Mtu, status)
    }

    override fun onDescriptorWrite(gatt: BluetoothGatt, descriptor: BluetoothGattDescriptor, status: Int) =
        complete(Op.Descriptor, status)

    override fun onCharacteristicWrite(
        gatt: BluetoothGatt,
        characteristic: BluetoothGattCharacteristic,
        status: Int,
    ) = complete(Op.Write, status)

    /** Android 13 and newer. */
    override fun onCharacteristicChanged(
        gatt: BluetoothGatt,
        characteristic: BluetoothGattCharacteristic,
        value: ByteArray,
    ) = notified(characteristic, value)

    /** Android 12 and older. On 13+ only the overload above is called, as it does not call super. */
    @Deprecated("Used before Android 13")
    @Suppress("DEPRECATION")
    override fun onCharacteristicChanged(gatt: BluetoothGatt, characteristic: BluetoothGattCharacteristic) {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) return
        notified(characteristic, characteristic.value ?: return)
    }

    private fun notified(characteristic: BluetoothGattCharacteristic, value: ByteArray) {
        if (characteristic.uuid != notifyUuid) return
        // Copy: before Android 13 the array belongs to the characteristic and is reused.
        listener?.onNotification(value.copyOf())
    }

    companion object {
        const val DEFAULT_MTU = 23
    }
}
