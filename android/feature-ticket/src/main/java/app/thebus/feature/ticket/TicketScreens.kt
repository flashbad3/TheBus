package app.thebus.feature.ticket

import android.graphics.BitmapFactory
import androidx.compose.foundation.Image
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.ListItem
import androidx.compose.material3.Tab
import androidx.compose.material3.TabRow
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier.Modifier
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.unit.dp
import app.thebus.core.network.TheBusApi
import app.thebus.core.network.TicketOut
import qrcode.QRCode

@Composable
fun MyTicketsScreen(api: TheBusApi, onOpen: (TicketOut) -> Unit) {
    var tab by remember { mutableIntStateOf(0) }
    var tickets by remember { mutableStateOf<List<TicketOut>>(emptyList()) }
    var loading by remember { mutableStateOf(false) }
    var error by remember { mutableStateOf<String?>(null) }

    LaunchedEffect(tab) {
        loading = true
        error = null
        try {
            tickets = api.tickets(if (tab == 0) "current" else "past")
        } catch (e: Exception) {
            error = e.message
            tickets = emptyList()
        } finally {
            loading = false
        }
    }

    Column(Modifier.fillMaxSize().padding(16.dp)) {
        Text("My Tickets", style = androidx.compose.material3.MaterialTheme.typography.headlineMedium)
        TabRow(selectedTabIndex = tab) {
            Tab(selected = tab == 0, onClick = { tab = 0 }, text = { Text("Current") })
            Tab(selected = tab == 1, onClick = { tab = 1 }, text = { Text("Past") })
        }
        if (loading) CircularProgressIndicator(Modifier.padding(24.dp))
        error?.let { Text(it) }
        if (!loading && tickets.isEmpty()) {
            Text(
                if (tab == 0) "No current tickets" else "No past tickets",
                modifier = Modifier.padding(24.dp),
            )
        }
        LazyColumn {
            items(tickets) { t ->
                ListItem(
                    headlineContent = { Text(t.ticketNumber) },
                    supportingContent = {
                        Column {
                            Text("${t.amountDisplay} · ${t.status}")
                            Text("Purchased ${formatPurchasedAt(t.bookedAt)}")
                        }
                    },
                    modifier = Modifier.padding(vertical = 4.dp),
                )
            }
        }
    }
}

@Composable
fun TicketDetailScreen(ticket: TicketOut) {
    val qrBitmap = remember(ticket.qrPayload) {
        runCatching {
            val png = QRCode.ofSquares().build(ticket.qrPayload).render().getBytes()
            BitmapFactory.decodeByteArray(png, 0, png.size)
        }.getOrNull()
    }
    Column(
        Modifier.padding(16.dp).fillMaxSize(),
        verticalArrangement = Arrangement.spacedBy(8.dp),
    ) {
        Text("Ticket", style = androidx.compose.material3.MaterialTheme.typography.headlineMedium)
        Text(ticket.ticketNumber)
        Text(ticket.amountDisplay)
        Text("Purchased ${formatPurchasedAt(ticket.bookedAt)}")
        Text("Show this QR to the conductor")
        qrBitmap?.let {
            Image(
                bitmap = it.asImageBitmap(),
                contentDescription = "Ticket QR",
                modifier = Modifier.size(220.dp),
            )
        }
        Text("Legs")
        ticket.legs.forEach { leg ->
            Text(
                "${leg.sequence}. ${leg.legType} " +
                    "${leg.fromStop?.name ?: "?"} → ${leg.toStop?.name ?: "?"} " +
                    "₹${leg.amountPaise / 100}",
            )
        }
    }
}

private fun formatPurchasedAt(iso: String): String {
    return runCatching {
        val instant = java.time.Instant.parse(iso)
        val zoned = instant.atZone(java.time.ZoneId.systemDefault())
        java.time.format.DateTimeFormatter.ofPattern("dd MMM yyyy, HH:mm:ss").format(zoned)
    }.getOrElse { iso }
}
