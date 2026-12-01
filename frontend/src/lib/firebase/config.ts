/**
 * Firebase configuration and initialization.
 *
 * Uses environment variables for all Firebase config values.
 * Never hardcode or log Firebase credentials.
 */

import { initializeApp, getApps, type FirebaseApp } from "firebase/app";
import { getAuth, setPersistence, browserLocalPersistence, type Auth } from "firebase/auth";

/**
 * Firebase configuration from environment variables.
 * All values are public (NEXT_PUBLIC_) but should not be logged.
 */
function getFirebaseConfig() {
  const config = {
    apiKey: process.env.NEXT_PUBLIC_FIREBASE_API_KEY,
    authDomain: process.env.NEXT_PUBLIC_FIREBASE_AUTH_DOMAIN,
    projectId: process.env.NEXT_PUBLIC_FIREBASE_PROJECT_ID,
    storageBucket: process.env.NEXT_PUBLIC_FIREBASE_STORAGE_BUCKET,
    messagingSenderId: process.env.NEXT_PUBLIC_FIREBASE_MESSAGING_SENDER_ID,
    appId: process.env.NEXT_PUBLIC_FIREBASE_APP_ID,
  };

  // Validate required fields are present
  const requiredFields = ["apiKey", "authDomain", "projectId", "appId"] as const;
  const missingFields = requiredFields.filter(
    (field) => !config[field]
  );

  if (missingFields.length > 0) {
    throw new Error(
      `Missing required Firebase config: ${missingFields.join(", ")}. ` +
        "Check your .env.local file."
    );
  }

  return config;
}

/**
 * Initialize Firebase app (singleton pattern).
 * Returns existing app if already initialized.
 */
export function getFirebaseApp(): FirebaseApp {
  const existingApps = getApps();
  if (existingApps.length > 0) {
    const app = existingApps[0];
    if (!app) {
      throw new Error("Firebase app initialization failed");
    }
    return app;
  }

  return initializeApp(getFirebaseConfig());
}

/**
 * Get Firebase Auth instance.
 */
export function getFirebaseAuth(): Auth {
  const auth = getAuth(getFirebaseApp());
  setPersistence(auth, browserLocalPersistence).catch(() => {});
  return auth;
}
