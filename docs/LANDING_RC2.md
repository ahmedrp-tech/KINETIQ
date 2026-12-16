> Historical RC2 design only. Its obsolete rendered pose assets and code are not included in the consolidated RC4 release. Current integration: LANDING_RC3.md.

# Phase 9 landing correction

The portrait uses 33 local, transparent WebP renders of an original articulated
humanoid authored in Blender. Cursor position selects a 3D pose and the
background light follows the pointer. A brief idle movement stops automatically.
The page uses a 2D canvas to present the pre-rendered 3D poses rather than
requiring a live WebGL scene. The default poster is an ordinary local WebP that
is visible immediately, including when animation fails or reduced motion is
enabled. No external scene, runtime download or autoplay video is needed.

Click the KINETIQ name inside the workspace to exit to the landing page.
The existing workspace unmount closes its control WebSocket and retains
the prior backend safety behavior. The logo does not reset or re-arm the robot.
The lab link, extra label and scene pause button have been removed. No motion,
IK, gripper, model, experiment database or safety logic was changed by this fix.

Verification: JavaScript syntax, all delivered WebP files and their SHA-256,
native-canvas decode and drawing tests for left/right cursor motion, poster
fallback, reduced motion and disposal/re-entry. The browser executable was
not available in the build environment; final Next production build and
interactive browser acceptance on Windows remain required.
