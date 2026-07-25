package app.thebus.feature.booking

import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.Button
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.ListItem
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier.Modifier
import androidx.compose.ui.unit.dp
import app.thebus.core.location.LocationProvider
import app.thebus.core.network.BusContextResponse
import app.thebus.core.network.CreateJourneyRequest
import app.thebus.core.network.DestinationOut
import app.thebus.core.network.TheBusApi
import app.thebus.core.payments.CheckoutOrder
import kotlinx.coroutines.launch

@Composable
fun HomeScreen(
    api: TheBusApi,
    locationProvider: LocationProvider,
    initialBusCode: String? = null,
    onCheckout: (CheckoutOrder) -> Unit,
) {
    var busCode by remember { mutableStateOf(initialBusCode.orEmpty()) }
    var context by remember { mutableStateOf<BusContextResponse?>(null) }
    var error by remember { mutableStateOf<String?>(null) }
    var loading by remember { mutableStateOf(false) }
    val scope = rememberCoroutineScope()

    Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
        Text("TheBus", style = androidx.compose.material3.MaterialTheme.typography.headlineMedium)
        Text("Tap NFC or enter bus code")
        OutlinedTextField(
            value = busCode,
            onValueChange = { busCode = it.uppercase() },
            label = { Text("Bus code") },
            modifier = Modifier.fillMaxWidth(),
        )
        Button(
            onClick = {
                scope.launch {
                    loading = true
                    error = null
                    try {
                        val loc = locationProvider.currentOrNull()
                        context = api.busContext(busCode.trim(), loc?.lat, loc?.lng)
                    } catch (e: Exception) {
                        error = e.message ?: "Failed"
                        context = null
                    } finally {
                        loading = false
                    }
                }
            },
            enabled = busCode.isNotBlank() && !loading,
        ) { Text("Find stops") }
        if (loading) CircularProgressIndicator()
        error?.let { Text(it) }
        context?.let { ctx ->
            Text("Boarding: ${ctx.boardingStop.name} · ${ctx.route.code}")
            LazyColumn(contentPadding = PaddingValues(vertical = 8.dp)) {
                items(ctx.destinations) { dest ->
                    DestinationRow(dest) {
                        scope.launch {
                            loading = true
                            try {
                                val journey = api.createJourney(
                                    CreateJourneyRequest(
                                        busCode = ctx.busCode,
                                        fromStopId = ctx.boardingStop.id,
                                        toStopId = dest.stop.id,
                                    ),
                                )
                                onCheckout(
                                    CheckoutOrder(
                                        orderId = journey.orderId,
                                        amountPaise = journey.amountPaise,
                                        keyId = journey.razorpayKeyId,
                                        journeyId = journey.journeyId,
                                    ),
                                )
                            } catch (e: Exception) {
                                error = e.message
                            } finally {
                                loading = false
                            }
                        }
                    }
                }
            }
        }
    }
}

@Composable
private fun DestinationRow(dest: DestinationOut, onClick: () -> Unit) {
    ListItem(
        headlineContent = { Text(dest.stop.name) },
        supportingContent = { Text(dest.amountDisplay) },
        modifier = Modifier
            .fillMaxWidth()
            .clickable(onClick = onClick),
    )
}
