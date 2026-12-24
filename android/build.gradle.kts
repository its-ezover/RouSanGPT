plugins {
    id("com.android.application") version "8.13.0" apply false
    // Python inside the app. 17.1 is the first one whose SQLite can search in texts (FTS5): knowledge.py needs that.
    id("com.chaquo.python") version "17.2.0" apply false
}
