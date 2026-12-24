import java.io.File

plugins {
    id("com.android.application")
    id("com.chaquo.python")
}

// collect.py puts the PC app's files here. build_apk.sh and GitHub run it before Gradle.
if (!file("src/main/python/server.py").exists()) {
    throw GradleException("The app's files are missing. Run 'python3 collect.py' in the android folder first (build_apk.sh does it).")
}

// gradlew assembleRelease -PappVersion=3.2.0     the version, as in the tag v3.2.0
val shownVersion = (findProperty("appVersion") as String?) ?: "0.1.0"

// Real phones are arm64-v8a. The emulator on GitHub is a PC: -Pabi=x86_64
val phoneAbi = (findProperty("abi") as String?) ?: "arm64-v8a"

// The key that signs the app (make_key.sh). Without it the app is signed with a throw-away key: good for a test, but
// Android then refuses it as an update of an app that was signed with another key.
val keyFile: String? = System.getenv("ANDROID_KEY_FILE")

android {
    namespace = "com.ezover.rousangpt"
    compileSdk = 36

    defaultConfig {
        applicationId = "com.ezover.rousangpt.app"
        minSdk = 24                                       // Android 7: the oldest that Python runs on
        targetSdk = 36
        versionName = shownVersion
        // Android only installs an update with a higher number. This one grows by itself, whoever builds the app: it counts
        // the ten minutes since the beginning of 2026.
        versionCode = ((System.currentTimeMillis() / 60_000L - 29_453_760L) / 10L).toInt()
        ndk { abiFilters += phoneAbi }
    }

    signingConfigs {
        if (keyFile != null) {
            create("own") {
                storeFile = File(keyFile)
                storeType = "PKCS12"
                storePassword = System.getenv("ANDROID_KEY_PASSWORD")
                keyAlias = "rousangpt"
                keyPassword = System.getenv("ANDROID_KEY_PASSWORD")
            }
        }
    }

    buildTypes {
        release {
            isMinifyEnabled = false                       // (Python calls the Java methods by their names)
            signingConfig = signingConfigs.getByName(if (keyFile != null) "own" else "debug")
        }
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_11
        targetCompatibility = JavaVersion.VERSION_11
    }
    androidResources { noCompress += "ogg" }              // the lessons' voices are small already
    lint { checkReleaseBuilds = false }
}

chaquopy {
    defaultConfig {
        version = "3.13"
        pip {
            install("-r", "../requirements.txt")
            if (phoneAbi == "arm64-v8a") {
                install("pypdfium2==5.16.0")              // the pictures of PDF pages; there is none for the emulator
            }
        }
    }
}
