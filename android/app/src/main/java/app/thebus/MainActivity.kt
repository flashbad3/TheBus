package app.thebus

import android.content.Intent
import android.os.Bundle
import android.widget.Toast
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.foundation.layout.padding
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.AccountCircle
import androidx.compose.material.icons.filled.ConfirmationNumber
import androidx.compose.material.icons.filled.Home
import androidx.compose.material.icons.filled.Map
import androidx.compose.material3.Icon
import androidx.compose.material3.NavigationBar
import androidx.compose.material3.NavigationBarItem
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier.Modifier
import androidx.compose.ui.unit.dp
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import androidx.navigation.compose.currentBackStackEntryAsState
import androidx.navigation.compose.rememberNavController
import app.thebus.core.network.ApiClient
import app.thebus.core.network.ConfirmPaymentRequest
import app.thebus.core.network.TicketOut
import app.thebus.core.nfc.BusCodeParser
import app.thebus.core.payments.CheckoutOrder
import app.thebus.feature.booking.HomeScreen
import app.thebus.feature.plan.PlanTripScreen
import app.thebus.feature.ticket.MyTicketsScreen
import app.thebus.feature.ticket.TicketDetailScreen
import com.razorpay.Checkout
import com.razorpay.PaymentData
import com.razorpay.PaymentResultWithDataListener
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import org.json.JSONObject

class MainActivity : ComponentActivity(), PaymentResultWithDataListener {
    private val api by lazy { ApiClient.create(BuildConfig.API_BASE_URL) }
    private var pendingOrder: CheckoutOrder? = null
    private var onTicket: ((TicketOut) -> Unit)? = null

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        Checkout.preload(applicationContext)
        val nfcCode = BusCodeParser.fromIntent(intent)
        setContent {
            val nav = rememberNavController()
            var lastTicket by remember { mutableStateOf<TicketOut?>(null) }
            var pendingCode by remember { mutableStateOf(nfcCode) }
            val scope = rememberCoroutineScope()
            onTicket = { t ->
                lastTicket = t
                nav.navigate("ticket")
            }

            Scaffold(
                bottomBar = {
                    val entry by nav.currentBackStackEntryAsState()
                    val route = entry?.destination?.route
                    NavigationBar {
                        NavigationBarItem(
                            selected = route == "home",
                            onClick = { nav.navigate("home") },
                            icon = { Icon(Icons.Default.Home, contentDescription = null) },
                            label = { Text("Home") },
                        )
                        NavigationBarItem(
                            selected = route == "plan",
                            onClick = { nav.navigate("plan") },
                            icon = { Icon(Icons.Default.Map, contentDescription = null) },
                            label = { Text("Plan") },
                        )
                        NavigationBarItem(
                            selected = route == "tickets",
                            onClick = { nav.navigate("tickets") },
                            icon = { Icon(Icons.Default.ConfirmationNumber, contentDescription = null) },
                            label = { Text("My Tickets") },
                        )
                        NavigationBarItem(
                            selected = route == "account",
                            onClick = { nav.navigate("account") },
                            icon = { Icon(Icons.Default.AccountCircle, contentDescription = null) },
                            label = { Text("Account") },
                        )
                    }
                },
            ) { padding ->
                NavHost(nav, startDestination = "home", modifier = Modifier.padding(padding)) {
                    composable("home") {
                        HomeScreen(
                            api = api,
                            initialBusCode = pendingCode,
                            onCheckout = { order ->
                                if (order.paymentMode == "razorpay") {
                                    pendingOrder = order
                                    startRazorpayCheckout(order)
                                } else {
                                    scope.launch {
                                        val paymentId = "pay_android_${System.currentTimeMillis()}"
                                        val signature = mockSignature(order.orderId, paymentId)
                                        val ticket = api.confirm(
                                            ConfirmPaymentRequest(
                                                journeyId = order.journeyId,
                                                razorpayOrderId = order.orderId,
                                                razorpayPaymentId = paymentId,
                                                razorpaySignature = signature,
                                            ),
                                        )
                                        lastTicket = ticket
                                        nav.navigate("ticket")
                                    }
                                }
                            },
                        )
                    }
                    composable("plan") {
                        PlanTripScreen(api) { _ -> }
                    }
                    composable("tickets") {
                        MyTicketsScreen(api) { t ->
                            lastTicket = t
                            nav.navigate("ticket")
                        }
                    }
                    composable("ticket") {
                        lastTicket?.let { TicketDetailScreen(it) }
                            ?: Text("No ticket", modifier = Modifier.padding(16.dp))
                    }
                    composable("account") {
                        Text("Account (prototype)", modifier = Modifier.padding(16.dp))
                    }
                }
            }
        }
    }

    private fun startRazorpayCheckout(order: CheckoutOrder) {
        try {
            val checkout = Checkout()
            checkout.setKeyID(order.keyId)
            val options = JSONObject()
            options.put("name", "TheBus")
            options.put("description", "Bus ticket")
            options.put("currency", "INR")
            options.put("amount", order.amountPaise)
            options.put("order_id", order.orderId)
            checkout.open(this, options)
        } catch (e: Exception) {
            Toast.makeText(this, e.message ?: "Checkout failed", Toast.LENGTH_LONG).show()
        }
    }

    override fun onPaymentSuccess(razorpayPaymentId: String?, paymentData: PaymentData?) {
        val order = pendingOrder ?: return
        val paymentId = paymentData?.paymentId ?: razorpayPaymentId ?: return
        val signature = paymentData?.signature ?: return
        val orderId = paymentData?.orderId ?: order.orderId
        CoroutineScope(Dispatchers.Main).launch {
            try {
                val ticket = api.confirm(
                    ConfirmPaymentRequest(
                        journeyId = order.journeyId,
                        razorpayOrderId = orderId,
                        razorpayPaymentId = paymentId,
                        razorpaySignature = signature,
                    ),
                )
                onTicket?.invoke(ticket)
            } catch (e: Exception) {
                Toast.makeText(this@MainActivity, e.message ?: "Confirm failed", Toast.LENGTH_LONG).show()
            }
        }
    }

    override fun onPaymentError(code: Int, response: String?, paymentData: PaymentData?) {
        Toast.makeText(this, response ?: "Payment failed ($code)", Toast.LENGTH_LONG).show()
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        setIntent(intent)
    }

    companion object {
        /** Matches backend mock when RAZORPAY_KEY_SECRET=replace_me */
        fun mockSignature(orderId: String, paymentId: String): String {
            val mac = javax.crypto.Mac.getInstance("HmacSHA256")
            mac.init(javax.crypto.spec.SecretKeySpec("replace_me".toByteArray(), "HmacSHA256"))
            return mac.doFinal("$orderId|$paymentId".toByteArray()).joinToString("") { "%02x".format(it) }
        }
    }
}
