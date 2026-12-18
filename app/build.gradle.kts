plugins {
    alias(libs.plugins.android.application)
    alias(libs.plugins.kotlin.compose)
    alias(libs.plugins.chaquopy)
}

android {
    namespace = "com.areimel.receiptprinter"
    compileSdk {
        version = release(37) { minorApiLevel = 2 }
    }

    defaultConfig {
        applicationId = "com.areimel.receiptprinter"
        minSdk = 26
        targetSdk = 36
        versionCode = 1
        versionName = "0.1.0"
        testInstrumentationRunner = "androidx.test.runner.AndroidJUnitRunner"
        // Python 3.12 and newer ship 64-bit only.
        ndk { abiFilters += listOf("arm64-v8a", "x86_64") }
    }

    buildTypes {
        release { isMinifyEnabled = false }
    }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    buildFeatures { compose = true }
}

// The print engine is the Python in ../python, the same code the desktop project runs.
chaquopy {
    defaultConfig {
        version = "3.12"  // the build machine needs python3.12 on its PATH
        pip {
            // pyStrich 0.21 asks for Pillow 12.3+, but the newest Android Pillow wheel is 11.0.0 and
            // works with it. So dependency resolution is off and every package is listed here.
            options("--no-deps")
            install("pillow==11.0.0")
            install("chaquopy-freetype")  // native libraries the Pillow and PyYAML wheels load
            install("chaquopy-libjpeg")
            install("chaquopy-libyaml")
            install("pyyaml")
            install("pyfiglet==1.0.4")
            install("pystrich==0.21")
            install("httpx==0.29.0")
            install("httpcore==1.0.9")
            install("h11==0.16.0")
            install("anyio==4.16.0")
            install("idna==3.22")
            install("certifi")
            install("typing-extensions")
        }
    }
    sourceSets {
        getByName("main") {
            srcDir("../python")
            exclude("tests/**")
        }
    }
}

dependencies {
    implementation(libs.androidx.core.ktx)
    implementation(libs.androidx.activity.compose)
    implementation(libs.androidx.lifecycle.viewmodel.compose)
    implementation(libs.androidx.lifecycle.runtime.compose)
    implementation(libs.androidx.datastore.preferences)
    implementation(libs.androidx.exifinterface)
    implementation(platform(libs.compose.bom))
    implementation(libs.compose.ui)
    implementation(libs.compose.ui.tooling.preview)
    implementation(libs.compose.material3)
    implementation(libs.compose.material.icons)
    implementation(libs.kotlinx.coroutines.android)
    debugImplementation(libs.compose.ui.tooling)

    testImplementation(libs.junit)
    testImplementation(libs.kotlinx.coroutines.test)
    androidTestImplementation(libs.junit)
    androidTestImplementation(libs.androidx.test.junit)
    androidTestImplementation(libs.androidx.test.runner)
    androidTestImplementation(libs.kotlinx.coroutines.test)
}
