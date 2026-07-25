pluginManagement {
    repositories {
        google()
        mavenCentral()
        gradlePluginPortal()
    }
}
dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)
    repositories {
        google()
        mavenCentral()
    }
}
rootProject.name = "TheBus"
include(":app")
include(":core-network")
include(":core-nfc")
include(":core-location")
include(":core-payments")
include(":feature-booking")
include(":feature-ticket")
include(":feature-plan")
