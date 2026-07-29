package app.thebus.core.payments

/**
 * Razorpay Checkout must use server order_id only.
 * Secret keys never ship in the APK — only razorpay_key_id (public).
 */
data class CheckoutOrder(
    val orderId: String,
    val amountPaise: Int,
    val keyId: String,
    val journeyId: String,
    val paymentMode: String = "mock",
)

object PaymentResultMapper {
    fun confirmBody(
        journeyId: String,
        orderId: String,
        paymentId: String,
        signature: String,
    ) = mapOf(
        "journey_id" to journeyId,
        "razorpay_order_id" to orderId,
        "razorpay_payment_id" to paymentId,
        "razorpay_signature" to signature,
    )
}
