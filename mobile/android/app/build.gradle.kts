import java.net.URI
import java.util.Base64

plugins {
    id("com.android.application")
    // The Flutter Gradle Plugin must be applied after the Android and Kotlin Gradle plugins.
    id("dev.flutter.flutter-gradle-plugin")
}

val signingEnvironment = listOf(
    "ANDROID_KEYSTORE_PATH",
    "ANDROID_KEYSTORE_PASSWORD",
    "ANDROID_KEY_ALIAS",
    "ANDROID_KEY_PASSWORD",
).associateWith { providers.environmentVariable(it).orNull }
val releaseKeystore = signingEnvironment["ANDROID_KEYSTORE_PATH"]?.let { file(it) }

android {
    namespace = "edu.school.studentdocuments.student_document_ms"
    compileSdk = flutter.compileSdkVersion
    ndkVersion = flutter.ndkVersion

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }

    defaultConfig {
        // TODO: Specify your own unique Application ID (https://developer.android.com/studio/build/application-id.html).
        applicationId = "edu.school.studentdocuments.student_document_ms"
        // You can update the following values to match your application needs.
        // For more information, see: https://flutter.dev/to/review-gradle-config.
        minSdk = flutter.minSdkVersion
        targetSdk = flutter.targetSdkVersion
        // Uses the version code from pubspec.yaml. When using split APKs, 1000 * ABI_VERSION
        // is added automatically by Flutter. (https://developer.android.com/studio/build/configure-apk-splits#configure-APK-versions)
        // You can force using the value of versionCode by specifying the `-P force-version-code-ignoring-abi=true`
        // flag during build.
        versionCode = flutter.versionCode
        versionName = flutter.versionName
    }

    signingConfigs {
        create("release") {
            storeFile = releaseKeystore
            storePassword = signingEnvironment["ANDROID_KEYSTORE_PASSWORD"]
            keyAlias = signingEnvironment["ANDROID_KEY_ALIAS"]
            keyPassword = signingEnvironment["ANDROID_KEY_PASSWORD"]
        }
    }

    buildTypes {
        release { signingConfig = signingConfigs.getByName("release") }
    }
}

tasks.matching { it.name == "preReleaseBuild" }.configureEach {
    doFirst {
        val missing = signingEnvironment.filterValues { it.isNullOrBlank() }.keys
        if (missing.isNotEmpty()) {
            throw GradleException("Release signing is missing: ${missing.joinToString()}.")
        }
        if (releaseKeystore?.isFile != true) {
            throw GradleException("ANDROID_KEYSTORE_PATH must point to the release keystore file.")
        }
        val configuredUrls = providers.gradleProperty("dart-defines").orNull.orEmpty()
            .split(',')
            .mapNotNull { runCatching { String(Base64.getDecoder().decode(it), Charsets.UTF_8) }.getOrNull() }
            .filter { it.startsWith("API_BASE_URL=") }
        val url = configuredUrls.singleOrNull()?.substringAfter('=')
            ?.let { runCatching { URI(it) }.getOrNull() }
        val validUrl = url != null && url.scheme in setOf("http", "https") && !url.host.isNullOrBlank() &&
            url.rawUserInfo == null && url.rawQuery == null && url.rawFragment == null && url.rawPath == "/api/v1/"
        if (!validUrl) {
            throw GradleException("Release builds require --dart-define=API_BASE_URL=http(s)://YOUR-HOST/api/v1/.")
        }
    }
}

kotlin {
    compilerOptions {
        jvmTarget = org.jetbrains.kotlin.gradle.dsl.JvmTarget.JVM_17
    }
}

flutter {
    source = "../.."
}
