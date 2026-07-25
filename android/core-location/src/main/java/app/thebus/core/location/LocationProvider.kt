package app.thebus.core.location

import android.annotation.SuppressLint
import android.content.Context
import com.google.android.gms.location.LocationServices
import com.google.android.gms.location.Priority
import com.google.android.gms.tasks.CancellationTokenSource
import kotlinx.coroutines.tasks.await

data class LatLng(val lat: Double, val lng: Double)

class LocationProvider(private val context: Context) {
    @SuppressLint("MissingPermission")
    suspend fun currentOrNull(): LatLng? {
        return try {
            val client = LocationServices.getFusedLocationProviderClient(context)
            val loc = client.getCurrentLocation(
                Priority.PRIORITY_BALANCED_POWER_ACCURACY,
                CancellationTokenSource().token,
            ).await()
            loc?.let { LatLng(it.latitude, it.longitude) }
        } catch (_: Exception) {
            null
        }
    }
}
