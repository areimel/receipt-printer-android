package com.areimel.receiptprinter.ui

import android.graphics.BitmapFactory
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.shadow
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.FilterQuality
import androidx.compose.ui.graphics.Outline
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.Shape
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.Density
import androidx.compose.ui.unit.LayoutDirection
import androidx.compose.ui.unit.dp

/** Shows [preview]: a message, a spinner, an error, or the exact print on a paper strip. */
@Composable
internal fun PreviewArea(preview: PreviewState, modifier: Modifier = Modifier) {
    when (preview) {
        is PreviewState.Empty -> CenteredText(preview.message, MaterialTheme.colorScheme.onSurfaceVariant, modifier)
        is PreviewState.Failed -> CenteredText(preview.message, MaterialTheme.colorScheme.error, modifier)
        PreviewState.Loading -> Box(modifier.fillMaxSize(), contentAlignment = Alignment.Center) {
            CircularProgressIndicator()
        }
        is PreviewState.Ready -> PaperStrip(preview, modifier)
    }
}

@Composable
private fun CenteredText(text: String, color: Color, modifier: Modifier) {
    Box(modifier.fillMaxSize().padding(24.dp), contentAlignment = Alignment.Center) {
        Text(text, color = color, textAlign = TextAlign.Center, style = MaterialTheme.typography.bodyLarge)
    }
}

@Composable
private fun PaperStrip(preview: PreviewState.Ready, modifier: Modifier) {
    val print = preview.print
    val bitmap = remember(print) {
        BitmapFactory.decodeByteArray(print.png, 0, print.png.size)?.asImageBitmap()
    }
    if (bitmap == null) {
        CenteredText("The preview could not be shown.", MaterialTheme.colorScheme.error, modifier)
        return
    }
    Column(
        modifier = modifier
            .fillMaxSize()
            .verticalScroll(rememberScrollState())
            .padding(horizontal = 16.dp, vertical = 16.dp),
        horizontalAlignment = Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.Top,
    ) {
        // The paper is real paper: always white with black ink, also in dark mode.
        Column(
            Modifier
                .widthIn(max = 384.dp)
                .fillMaxWidth()
                .shadow(6.dp, TornBottomShape)
                .background(Color.White, TornBottomShape),
        ) {
            Image(
                bitmap = bitmap,
                contentDescription = "Print preview",
                modifier = Modifier
                    .fillMaxWidth()
                    .aspectRatio(bitmap.width.toFloat() / bitmap.height.toFloat())
                    .testTag("print-preview"),
                contentScale = ContentScale.FillBounds,
                filterQuality = FilterQuality.None,
            )
            Spacer(Modifier.height(10.dp))
        }
    }
}

/** A rectangle whose bottom edge is a row of small teeth, like paper torn off a roll. */
private object TornBottomShape : Shape {
    override fun createOutline(size: Size, layoutDirection: LayoutDirection, density: Density): Outline {
        val tooth = with(density) { 5.dp.toPx() }
        val step = tooth * 2f
        val path = Path().apply {
            moveTo(0f, 0f)
            lineTo(size.width, 0f)
            lineTo(size.width, size.height - tooth)
            var x = size.width
            while (x > 0f) {
                lineTo((x - step / 2f).coerceAtLeast(0f), size.height)
                x = (x - step).coerceAtLeast(0f)
                lineTo(x, size.height - tooth)
            }
            close()
        }
        return Outline.Generic(path)
    }
}
