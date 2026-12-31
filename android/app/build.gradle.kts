import java.io.File
import java.util.Properties
import java.util.zip.ZipFile
import java.util.zip.ZipInputStream
import org.gradle.api.DefaultTask
import org.gradle.api.file.ConfigurableFileCollection
import org.gradle.api.file.DirectoryProperty
import org.gradle.api.provider.Property
import org.gradle.api.tasks.Input
import org.gradle.api.tasks.InputFiles
import org.gradle.api.tasks.Optional
import org.gradle.api.tasks.OutputDirectory
import org.gradle.api.tasks.TaskAction

plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
}

val disAbis: List<String> = (providers.gradleProperty("dis.abis").orNull ?: "arm64-v8a,armeabi-v7a,x86_64")
    .split(",").map { it.trim() }.filter { it.isNotEmpty() }
val disIncludeBundledVersions: Boolean =
    providers.gradleProperty("dis.ytdlp.bundled").orNull?.toBoolean() ?: true
val disBundledYtDlpVersion = "2026.12.12"

val keystorePropsFile = rootProject.file("keystore.properties")
val keystoreProps = Properties().apply {
    if (keystorePropsFile.isFile) keystorePropsFile.inputStream().use { load(it) }
}

/**
 * Builds the generated assets/yt-dlp folder at build time:
 *  - the yt-dlp binary from vendor/yt-dlp/yt-dlp (single source of truth for the
 *    zipapp the app copies into its private storage on first launch), and
 *  - the yt-dlp from youtubedl-android's res/raw/ytdlp as a fallback plus its
 *    version file, so first launch can pick the newer engine automatically.
 */
abstract class BundleYtDlpTask : DefaultTask() {
    @get:InputFiles
    abstract val libraryAarFiles: ConfigurableFileCollection

    @get:Input
    @get:Optional
    abstract val vendorYtDlpPath: Property<String>

    @get:Input
    abstract val withBundled: Property<Boolean>

    @get:OutputDirectory
    abstract val outputDir: DirectoryProperty

    @TaskAction
    fun run() {
        val out = outputDir.get().asFile.resolve("yt-dlp")
        out.deleteRecursively()
        out.mkdirs()

        if (withBundled.get()) {
            var found = false
            for (aar in libraryAarFiles.files) {
                if (!aar.name.startsWith("library-")) continue
                ZipFile(aar).use { zip ->
                    val entry = zip.getEntry("res/raw/ytdlp") ?: return@use
                    val bytes = zip.getInputStream(entry).use { it.readBytes() }
                    out.resolve("library-ytdlp").writeBytes(bytes)
                    val zipStart = indexOfZipStart(bytes)
                    if (zipStart >= 0) {
                        val version = readYtDlpVersion(bytes, zipStart)
                        if (version != null) out.resolve("engine-library.version.txt").writeText(version)
                    }
                    found = true
                }
            }
            logger.lifecycle("DiS: extracted the library's bundled yt-dlp asset: $found")
        }

        val vendor = vendorYtDlpPath.orNull?.let { File(it) }
        if (vendor != null && vendor.isFile && vendor.length() > 0) {
            vendor.copyTo(out.resolve("yt-dlp"), overwrite = true)
            logger.lifecycle("DiS: packaged yt-dlp ${vendor.length()} bytes from vendor/yt-dlp/yt-dlp.")
        } else {
            logger.lifecycle("DiS: no vendor/yt-dlp/yt-dlp found; using the library's bundled engine.")
        }
    }

    /** Offset of the first ZIP local-file header inside the yt-dlp zipapp asset. */
    private fun indexOfZipStart(bytes: ByteArray): Int {
        for (i in 0 until bytes.size - 3) {
            if (bytes[i] == 'P'.code.toByte() && bytes[i + 1] == 'K'.code.toByte() &&
                bytes[i + 2] == 3.toByte() && bytes[i + 3] == 4.toByte()
            ) return i
        }
        return -1
    }

    /** Reads __version__ from yt_dlp/version.py inside the zipapp that starts at [zipStart]. */
    private fun readYtDlpVersion(bytes: ByteArray, zipStart: Int): String? {
        return try {
            val stream = bytes.inputStream().also { it.skipNBytes(zipStart.toLong()) }
            ZipInputStream(stream).use { nested ->
                var item = nested.nextEntry
                while (item != null) {
                    if (!item.isDirectory && item.name.endsWith("yt_dlp/version.py")) {
                        val text = nested.readBytes().toString(Charsets.UTF_8)
                        return Regex("__version__\\s*=\\s*['\"]([^'\"]+)['\"]").find(text)?.groupValues?.get(1)
                    }
                    item = nested.nextEntry
                }
            }
            null
        } catch (_: Exception) {
            null
        }
    }
}

val vendorYtDlp = rootProject.layout.projectDirectory.file("vendor/yt-dlp/yt-dlp")
val generatedYtDlpAssets = layout.buildDirectory.dir("generated/ytdlpAssets")
val ytdlpLibraryAarFiles = configurations.detachedConfiguration(
    dependencies.create("io.github.junkfood02.youtubedl-android:library:0.18.1")
)
val bundleYtDlp = tasks.register<BundleYtDlpTask>("bundleYtDlp") {
    group = "build"
    description = "Prepares the yt-dlp asset bundled into the APK."
    libraryAarFiles.from(ytdlpLibraryAarFiles)
    vendorYtDlpPath.set(provider { vendorYtDlp.asFile.absolutePath })
    withBundled.set(disIncludeBundledVersions)
    outputDir.set(generatedYtDlpAssets)
}

androidComponents {
    onVariants { variant ->
        variant.sources.assets?.addGeneratedSourceDirectory(bundleYtDlp, BundleYtDlpTask::outputDir)
    }
}

android {
    namespace = "com.tahakelley.dis"
    compileSdk = 35
    buildToolsVersion = "35.0.0"

    defaultConfig {
        applicationId = "com.tahakelley.dis"
        minSdk = 29
        targetSdk = 35
        versionCode = 1
        versionName = "1.0.0"

        vectorDrawables {
            useSupportLibrary = true
        }
        ndk {
            abiFilters += disAbis
        }
        buildConfigField("String", "BUNDLED_YTDLP_VERSION", "\"$disBundledYtDlpVersion\"")
    }

    signingConfigs {
        create("release") {
            if (keystorePropsFile.isFile) {
                storeFile = rootProject.file(keystoreProps.getProperty("storeFile"))
                storePassword = keystoreProps.getProperty("storePassword")
                keyAlias = keystoreProps.getProperty("keyAlias")
                keyPassword = keystoreProps.getProperty("keyPassword")
            }
        }
    }

    buildTypes {
        debug {
            applicationIdSuffix = ".debug"
            versionNameSuffix = "-debug"
        }
        release {
            isMinifyEnabled = false
            signingConfig = signingConfigs.getByName("release")
            proguardFiles(
                getDefaultProguardFile("proguard-android-optimize.txt"),
                "proguard-rules.pro"
            )
        }
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    kotlinOptions {
        jvmTarget = "17"
    }

    buildFeatures {
        viewBinding = true
        buildConfig = true
    }

    testOptions {
        unitTests.isReturnDefaultValues = true
    }

    lint {
        checkReleaseBuilds = false
        abortOnError = false
    }

    packaging {
        resources {
            excludes += setOf(
                "META-INF/DEPENDENCIES",
                "META-INF/LICENSE*",
                "META-INF/NOTICE*",
                "META-INF/ASL2.0",
                "META-INF/*.kotlin_module",
                "META-INF/versions/9/OSGI-INF/MANIFEST.MF"
            )
        }
    }
}

dependencies {
    implementation("androidx.core:core-ktx:1.13.1")
    implementation("androidx.appcompat:appcompat:1.7.0")
    implementation("com.google.android.material:material:1.12.0")
    implementation("androidx.activity:activity-ktx:1.9.3")
    implementation("androidx.fragment:fragment-ktx:1.7.1")
    implementation("androidx.recyclerview:recyclerview:1.3.2")
    implementation("androidx.lifecycle:lifecycle-runtime-ktx:2.8.7")
    implementation("androidx.lifecycle:lifecycle-viewmodel-ktx:2.8.7")
    implementation("org.jetbrains.kotlinx:kotlinx-coroutines-android:1.8.1")

    // Local yt-dlp + FFmpeg + Python 3.12 engine (GPL-3.0, see THIRD_PARTY_NOTICES.md).
    implementation("io.github.junkfood02.youtubedl-android:library:0.18.1")
    implementation("io.github.junkfood02.youtubedl-android:ffmpeg:0.18.1")

    testImplementation("junit:junit:4.13.2")
    testImplementation("org.json:json:20240303")
}
