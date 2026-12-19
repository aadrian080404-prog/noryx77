plugins { id("com.android.application"); id("org.jetbrains.kotlin.android") }

android {
    namespace = "com.noryx.browser"
    compileSdk = 34
    defaultConfig { applicationId = "com.noryx.browser"; minSdk = 24; targetSdk = 34; versionCode = 1; versionName = "0.1.0" }
    compileOptions { sourceCompatibility = JavaVersion.VERSION_17; targetCompatibility = JavaVersion.VERSION_17 }
    kotlinOptions { jvmTarget = "17" }
    buildFeatures {
        viewBinding = true
        buildConfig = true
    }
}

dependencies {
    implementation("androidx.core:core-ktx:1.13.1")
    implementation("androidx.appcompat:appcompat:1.7.0")
    testImplementation("junit:junit:4.13.2")
    // Android framework org.json methods are stubs in local JVM unit tests.
    testImplementation("org.json:json:20240303")
}
