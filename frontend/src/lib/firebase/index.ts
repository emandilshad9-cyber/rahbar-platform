/**
 * Firebase module exports.
 */

export { getFirebaseApp, getFirebaseAuth } from "./config";
export {
  getIdToken,
  signInWithGoogle,
  signInWithEmail,
  signUpWithEmail,
  signOut,
  onAuthChange,
  getCurrentUser,
} from "./auth";