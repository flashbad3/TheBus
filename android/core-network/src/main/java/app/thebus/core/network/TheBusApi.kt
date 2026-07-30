package app.thebus.core.network

import com.squareup.moshi.Json
import com.squareup.moshi.JsonClass
import retrofit2.http.Body
import retrofit2.http.GET
import retrofit2.http.POST
import retrofit2.http.Path
import retrofit2.http.Query

@JsonClass(generateAdapter = true)
data class StopBrief(
    val id: String,
    val code: String,
    val name: String,
    val sequence: Int? = null,
    val lat: Double? = null,
    val lng: Double? = null,
)

@JsonClass(generateAdapter = true)
data class DestinationOut(
    val stop: StopBrief,
    @Json(name = "amount_paise") val amountPaise: Int,
    @Json(name = "amount_display") val amountDisplay: String,
)

@JsonClass(generateAdapter = true)
data class BusContextResponse(
    @Json(name = "bus_code") val busCode: String,
    val route: RouteBrief,
    @Json(name = "boarding_stop") val boardingStop: StopBrief,
    val destinations: List<DestinationOut>,
    @Json(name = "route_stops") val routeStops: List<StopBrief> = emptyList(),
    @Json(name = "config_version") val configVersion: Int,
)

@JsonClass(generateAdapter = true)
data class BusStopsResponse(
    @Json(name = "bus_code") val busCode: String,
    val route: RouteBrief,
    val stops: List<StopBrief>,
    @Json(name = "config_version") val configVersion: Int,
)

@JsonClass(generateAdapter = true)
data class BusListItem(
    @Json(name = "bus_code") val busCode: String,
    val route: RouteBrief,
)

@JsonClass(generateAdapter = true)
data class BusListResponse(
    val buses: List<BusListItem>,
)

@JsonClass(generateAdapter = true)
data class RouteBrief(val code: String, val name: String)

@JsonClass(generateAdapter = true)
data class CreateJourneyRequest(
    @Json(name = "bus_code") val busCode: String,
    @Json(name = "from_stop_id") val fromStopId: String,
    @Json(name = "to_stop_id") val toStopId: String,
    val source: String = "nfc",
)

@JsonClass(generateAdapter = true)
data class CreateJourneyResponse(
    @Json(name = "journey_id") val journeyId: String,
    @Json(name = "order_id") val orderId: String,
    @Json(name = "amount_paise") val amountPaise: Int,
    @Json(name = "razorpay_key_id") val razorpayKeyId: String,
    val status: String,
    @Json(name = "payment_mode") val paymentMode: String = "mock",
)

@JsonClass(generateAdapter = true)
data class TicketLite(
    val id: String,
    @Json(name = "ticket_number") val ticketNumber: String,
    @Json(name = "amount_display") val amountDisplay: String,
    @Json(name = "qr_payload") val qrPayload: String,
    val status: String,
)

@JsonClass(generateAdapter = true)
data class JourneyStatusResponse(
    @Json(name = "journey_id") val journeyId: String,
    val status: String,
    @Json(name = "amount_paise") val amountPaise: Int,
    @Json(name = "order_id") val orderId: String? = null,
    @Json(name = "payment_status") val paymentStatus: String? = null,
    @Json(name = "ticket_id") val ticketId: String? = null,
    val ticket: TicketLite? = null,
)

@JsonClass(generateAdapter = true)
data class ConfirmPaymentRequest(
    @Json(name = "journey_id") val journeyId: String,
    @Json(name = "razorpay_order_id") val razorpayOrderId: String,
    @Json(name = "razorpay_payment_id") val razorpayPaymentId: String,
    @Json(name = "razorpay_signature") val razorpaySignature: String,
)

@JsonClass(generateAdapter = true)
data class TicketLegOut(
    val sequence: Int,
    @Json(name = "leg_type") val legType: String,
    @Json(name = "route_code") val routeCode: String? = null,
    @Json(name = "from_stop") val fromStop: LegStop? = null,
    @Json(name = "to_stop") val toStop: LegStop? = null,
    @Json(name = "amount_paise") val amountPaise: Int,
    val instructions: String = "",
)

@JsonClass(generateAdapter = true)
data class LegStop(val id: String? = null, val code: String? = null, val name: String? = null)

@JsonClass(generateAdapter = true)
data class TicketOut(
    val id: String,
    @Json(name = "journey_id") val journeyId: String,
    @Json(name = "ticket_number") val ticketNumber: String,
    @Json(name = "total_amount_paise") val totalAmountPaise: Int,
    @Json(name = "amount_display") val amountDisplay: String,
    @Json(name = "qr_payload") val qrPayload: String,
    val status: String,
    @Json(name = "booked_at") val bookedAt: String,
    @Json(name = "valid_until") val validUntil: String,
    val legs: List<TicketLegOut>,
)

@JsonClass(generateAdapter = true)
data class LatLng(val lat: Double, val lng: Double)

@JsonClass(generateAdapter = true)
data class PlanRequest(val origin: LatLng, val destination: LatLng)

@JsonClass(generateAdapter = true)
data class PlanResponse(
    @Json(name = "planner_engine") val plannerEngine: String,
    val legs: List<PlanLegOut>,
    @Json(name = "total_amount_paise") val totalAmountPaise: Int,
    @Json(name = "amount_display") val amountDisplay: String,
    val payable: Boolean,
    /** BUS leg sequences we could not price from Neon — Pay stays disabled */
    @Json(name = "unpriced_bus_legs") val unpricedBusLegs: List<Int> = emptyList(),
)

@JsonClass(generateAdapter = true)
data class PlanLegOut(
    val sequence: Int,
    @Json(name = "leg_type") val legType: String,
    @Json(name = "route_id") val routeId: String? = null,
    @Json(name = "route_code") val routeCode: String? = null,
    @Json(name = "from_stop") val fromStop: StopRef,
    @Json(name = "to_stop") val toStop: StopRef,
    @Json(name = "amount_paise") val amountPaise: Int = 0,
    @Json(name = "walk_meters") val walkMeters: Int? = null,
    val instructions: String = "",
)

@JsonClass(generateAdapter = true)
data class StopRef(
    val id: String? = null,
    val code: String? = null,
    val name: String,
)

interface TheBusApi {
    @GET("buses")
    suspend fun listBuses(): BusListResponse

    @GET("buses/{busCode}/stops")
    suspend fun busStops(
        @Path("busCode") busCode: String,
    ): BusStopsResponse

    @GET("buses/{busCode}/context")
    suspend fun busContext(
        @Path("busCode") busCode: String,
        @Query("lat") lat: Double? = null,
        @Query("lng") lng: Double? = null,
        @Query("boarding_stop_id") boardingStopId: String? = null,
    ): BusContextResponse

    @POST("journeys")
    suspend fun createJourney(@Body body: CreateJourneyRequest): CreateJourneyResponse

    @GET("journeys/{journeyId}")
    suspend fun journeyStatus(@Path("journeyId") journeyId: String): JourneyStatusResponse

    @POST("journeys/plan")
    suspend fun plan(@Body body: PlanRequest): PlanResponse

    @POST("payments/confirm")
    suspend fun confirm(@Body body: ConfirmPaymentRequest): TicketOut

    @GET("tickets")
    suspend fun tickets(@Query("scope") scope: String): List<TicketOut>

    @GET("tickets/{id}")
    suspend fun ticket(@Path("id") id: String): TicketOut
}
