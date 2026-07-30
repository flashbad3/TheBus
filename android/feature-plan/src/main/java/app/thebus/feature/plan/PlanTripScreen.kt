package app.thebus.feature.plan

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.Button
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier.modifier
import androidx.compose.ui.unit.dp
import app.thebus.core.network.LatLng
import app.thebus.core.network.PlanRequest
import app.thebus.core.network.PlanResponse
import app.thebus.core.network.TheBusApi
import kotlinx.coroutines.launch

@Composable
fun PlanTripScreen(api: TheBusApi, onPayablePlan: (PlanResponse) -> Unit) {
    var oLat by remember { mutableStateOf("12.9767") }
    var oLng by remember { mutableStateOf("77.5713") }
    var dLat by remember { mutableStateOf("12.8452") }
    var dLng by remember { mutableStateOf("77.6600") }
    var plan by remember { mutableStateOf<PlanResponse?>(null) }
    var error by remember { mutableStateOf<String?>(null) }
    val scope = rememberCoroutineScope()

    Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
        Text("Plan trip", style = androidx.compose.material3.MaterialTheme.typography.headlineMedium)
        Text("Map SDK hooks in — enter coords for prototype")
        OutlinedTextField(oLat, { oLat = it }, label = { Text("Origin lat") }, modifier = Modifier.fillMaxWidth())
        OutlinedTextField(oLng, { oLng = it }, label = { Text("Origin lng") }, modifier = Modifier.fillMaxWidth())
        OutlinedTextField(dLat, { dLat = it }, label = { Text("Dest lat") }, modifier = Modifier.fillMaxWidth())
        OutlinedTextField(dLng, { dLng = it }, label = { Text("Dest lng") }, modifier = Modifier.fillMaxWidth())
        Button(onClick = {
            scope.launch {
                try {
                    plan = api.plan(
                        PlanRequest(
                            origin = LatLng(oLat.toDouble(), oLng.toDouble()),
                            destination = LatLng(dLat.toDouble(), dLng.toDouble()),
                        ),
                    )
                    error = null
                } catch (e: Exception) {
                    error = e.message
                }
            }
        }) { Text("Plan") }
        error?.let { Text(it) }
        plan?.let { p ->
            Text("Total ${p.amountDisplay} · engine=${p.plannerEngine}")
            if (!p.payable && p.unpricedBusLegs.isNotEmpty()) {
                Text("Unpriced BUS legs: ${p.unpricedBusLegs.joinToString()}")
            }
            LazyColumn {
                items(p.legs) { leg ->
                    val walk =
                        if (leg.legType == "WALK" && leg.walkMeters != null) " · ${leg.walkMeters}m" else ""
                    val code = leg.routeCode?.let { " $it" } ?: ""
                    Text(
                        "${leg.sequence}. ${leg.legType}$code ${leg.fromStop.name} → ${leg.toStop.name}$walk ₹${leg.amountPaise / 100}",
                    )
                }
            }
            Button(
                onClick = { onPayablePlan(p) },
                enabled = p.payable,
            ) { Text(if (p.payable) "Approve & pay ${p.amountDisplay}" else "Not payable") }
        }
    }
}
