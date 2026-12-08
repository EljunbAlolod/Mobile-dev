package edu.school.studentdocuments.student_document_ms

import android.graphics.Bitmap
import android.graphics.Color
import android.graphics.pdf.PdfRenderer
import android.os.ParcelFileDescriptor
import io.flutter.embedding.android.FlutterActivity
import io.flutter.embedding.engine.FlutterEngine
import io.flutter.plugin.common.MethodChannel
import java.io.ByteArrayOutputStream
import java.io.File
import kotlin.math.max
import kotlin.math.min

class MainActivity : FlutterActivity() {
    override fun configureFlutterEngine(flutterEngine: FlutterEngine) {
        super.configureFlutterEngine(flutterEngine)
        MethodChannel(flutterEngine.dartExecutor.binaryMessenger, "student_documents/pdf")
            .setMethodCallHandler { call, result ->
                if (call.method != "render") {
                    result.notImplemented()
                    return@setMethodCallHandler
                }
                val bytes = call.argument<ByteArray>("pdf")
                val index = call.argument<Int>("page")
                if (bytes == null || bytes.size !in 1..(5 * 1024 * 1024) || index == null || index < 0) {
                    result.error("invalid_pdf", "Invalid attachment.", null)
                    return@setMethodCallHandler
                }
                Thread {
                    try {
                        val preview = renderPdfPage(bytes, index)
                        runOnUiThread { result.success(preview) }
                    } catch (_: Exception) {
                        runOnUiThread { result.error("invalid_pdf", "Could not read the PDF.", null) }
                    }
                }.start()
            }
    }

    private fun renderPdfPage(bytes: ByteArray, index: Int): Map<String, Any> {
        val file = File.createTempFile("preview-", ".pdf", cacheDir)
        try {
            file.writeBytes(bytes)
            val descriptor = ParcelFileDescriptor.open(file, ParcelFileDescriptor.MODE_READ_ONLY)
            val renderer = try {
                PdfRenderer(descriptor)
            } catch (error: Exception) {
                descriptor.close()
                throw error
            }
            file.delete() // The open descriptor remains readable; no reusable file path is needed.
            renderer.use { pdf ->
                pdf.openPage(index).use { page ->
                    val scale = min(1800.0 / max(page.width, page.height), 3.0)
                    val bitmap = Bitmap.createBitmap(max(1, (page.width * scale).toInt()), max(1, (page.height * scale).toInt()), Bitmap.Config.ARGB_8888)
                    try {
                        bitmap.eraseColor(Color.WHITE)
                        page.render(bitmap, null, null, PdfRenderer.Page.RENDER_MODE_FOR_DISPLAY)
                        val output = ByteArrayOutputStream()
                        bitmap.compress(Bitmap.CompressFormat.PNG, 100, output)
                        return mapOf("count" to pdf.pageCount, "image" to output.toByteArray())
                    } finally {
                        bitmap.recycle()
                    }
                }
            }
        } finally {
            file.delete()
        }
    }
}
