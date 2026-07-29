package app.thebus.feature.booking

import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.Button
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.ExposedDropdownMenuBox
import androidx.compose.material3.ExposedDropdownMenuDefaults
import androidx.compose.material3.ListItem
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier.Modifier
import androidx.compose.ui.unit.dp
import app.thebus.core.network.BusContextResponse
import app.thebus.core.network.BusListItem
import app.thebus.core.network.CreateJourneyRequest
import app.thebus.core.network.DestinationOut
import app.thebus.core.network.StopBrief
import app.thebus.core.network.TheBusApi
import app.thebus.core.payments.CheckoutOrder
import kotlinx.coroutines.launch

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun HomeScreen(
    api: TheBusApi,
    initialBusCode: String? = null,
    onCheckout: (CheckoutOrder) -> Unit,
) {
    var buses by remember { mutableStateOf<List<BusListItem>>(emptyList()) }
    var busCode by remember { mutableStateOf(initialBusCode.orEmpty()) }
    var busExpanded by remember { mutableStateOf(false) }
    var routeStops by remember { mutableStateOf<List<StopBrief>>(emptyList()) }
    var routeLabel by remember { mutableStateOf("") }
    var fromStop by remember { mutableStateOf<StopBrief?>(null) }
    var context by remember { mutableStateOf<BusContextResponse?>(null) }
    var fromExpanded by remember { mutableStateOf(false) }
    var error by remember { mutableStateOf<String?>(null) }
    var loading by remember { mutableStateOf(false) }
    val scope = rememberCoroutineScope()

    fun loadRoute(code: String) {
        scope.launch {
            loading = true
            error = null
            context = null
            fromStop = null
            try {
                val stops = api.busStops(code.trim())
                routeStops = stops.stops
                routeLabel = "${stops.route.code} · ${stops.route.name}"
                val first = stops.stops.firstOrNull()
                if (first != null) {
                    fromStop = first
                    context = api.busContext(busCode = code.trim(), boardingStopId = first.id)
                }
            } catch (e: Exception) {
                error = e.message ?: "Failed"
                routeStops = emptyList()
            } finally {
                loading = false
            }
        }
    }

    LaunchedEffect(Unit) {
        loading = true
        try {
            buses = api.listBuses().buses
            val pick = initialBusCode?.takeIf { it.isNotBlank() }
                ?: buses.firstOrNull()?.busCode
                ?: "DEMO001"
            busCode = pick
            loadRoute(pick)
        } catch (e: Exception) {
            error = e.message
        } finally {
            loading = false
        }
    }

    fun loadDestinations(stop: StopBrief) {
        scope.launch {
            loading = true
            error = null
            try {
                context = api.busContext(busCode = busCode.trim(), boardingStopId = stop.id)
            } catch (e: Exception) {
                error = e.message ?: "Failed to load destinations"
                context = null
            } finally {
                loading = false
            }
        }
    }

    Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
        Text("TheBus", style = androidx.compose.material3.MaterialTheme.typography.headlineMedium)
        Text("Select bus → From → To → pay")

        ExposedDropdownMenuBox(expanded = busExpanded, onExpandedChange = { busExpanded = !busExpanded }) {
            OutlinedTextField(
                value = buses.find { it.busCode == busCode }?.let { "${it.busCode} — ${it.route.code}" } ?: busCode,
                onValueChange = {},
                readOnly = true,
                label = { Text("Bus code") },
                trailingIcon = { ExposedDropdownMenuDefaults.TrailingIcon(expanded = busExpanded) },
                modifier = Modifier.menuAnchor().fillMaxWidth(),
            )
            ExposedDropdownMenu(expanded = busExpanded, onDismissRequest = { busExpanded = false }) {
                buses.forEach { b ->
                    DropdownMenuItem(
                        text = { Text("${b.busCode} — ${b.route.code} ${b.route.name}") },
                        onClick = {
                            busCode = b.busCode
                            busExpanded = false
                            loadRoute(b.busCode)
                        },
                    )
                }
            }
        }

        Button(
            onClick = { if (busCode.isNotBlank()) loadRoute(busCode) },
            enabled = busCode.isNotBlank() && !loading,
        ) { Text("Load route") }

        if (loading) CircularProgressIndicator()
        error?.let { Text(it) }

        if (routeStops.isNotEmpty()) {
            Text(routeLabel)
            ExposedDropdownMenuBox(expanded = fromExpanded, onExpandedChange = { fromExpanded = !fromExpanded }) {
                OutlinedTextField(
                    value = fromStop?.let { "${it.sequence ?: ""}. ${it.name}".trimStart('.', ' ') } ?: "",
                    onValueChange = {},
                    readOnly = true,
                    label = { Text("From (boarding)") },
                    trailingIcon = { ExposedDropdownMenuDefaults.TrailingIcon(expanded = fromExpanded) },
                    modifier = Modifier.menuAnchor().fillMaxWidth(),
                )
                ExposedDropdownMenu(expanded = fromExpanded, onDismissRequest = { fromExpanded = false }) {
                    routeStops.forEach { stop ->
                        DropdownMenuItem(
                            text = {
                                Text(buildString {
                                    stop.sequence?.let { append("$it. ") }
                                    append(stop.name)
                                })
                            },
                            onClick = {
                                fromStop = stop
                                fromExpanded = false
                                loadDestinations(stop)
                            },
                        )
                    }
                }
            }

            context?.let { ctx ->
                Text("To (destination) — tap fare to pay")
                if (ctx.destinations.isEmpty()) Text("No destinations ahead on this route.")
                LazyColumn(contentPadding = PaddingValues(vertical = 8.dp)) {
                    items(ctx.destinations) { dest ->
                        DestinationRow(dest) {
                            val from = fromStop ?: return@DestinationRow
                            scope.launch {
                                loading = true
                                try {
                                    val journey = api.createJourney(
                                        CreateJourneyRequest(
                                            busCode = ctx.busCode,
                                            fromStopId = from.id,
                                            toStopId = dest.stop.id,
                                        ),
                                    )
                                    onCheckout(
                                        CheckoutOrder(
                                            orderId = journey.orderId,
                                            amountPaise = journey.amountPaise,
                                            keyId = journey.razorpayKeyId,
                                            journeyId = journey.journeyId,
                                            paymentMode = journey.paymentMode,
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
}

@Composable
private fun DestinationRow(dest: DestinationOut, onClick: () -> Unit) {
    ListItem(
        headlineContent = { Text(dest.stop.name) },
        supportingContent = { Text(dest.amountDisplay) },
        modifier = Modifier.fillMaxWidth().clickable(onClick = onClick),
    )
}
