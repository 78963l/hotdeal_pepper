plugins { id("com.android.application") }
android {
    namespace = "kr.huchu.price"
    compileSdk = (project.findProperty("huchuCompileSdk") as String?)?.toInt() ?: 35
    defaultConfig {
        applicationId = "kr.huchu.price"
        minSdk = 29
        targetSdk = (project.findProperty("huchuCompileSdk") as String?)?.toInt() ?: 35
        versionCode = 1
        versionName = "1.0"
    }
    buildTypes { getByName("debug") { isMinifyEnabled = false } }
    compileOptions { sourceCompatibility = JavaVersion.VERSION_17; targetCompatibility = JavaVersion.VERSION_17 }
}
