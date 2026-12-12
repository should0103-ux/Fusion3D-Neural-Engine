# Calibrated 3D camera recovery

The optional OpenCV Python module scripts/camera_recovery.py estimates actual 3D camera extrinsics using known static world landmarks and their image observations. It uses robust PnP, reprojection refinement, inlier checks and a coordinate conversion to the native Fusion3D camera convention.

Input manifest: calibration {width,height,focalPixels}, fps (integer), world (list of 3D points in Fusion3D coordinates), frames (ordered records {frame,pixels}, zero based contiguous). Each frame must have at least eight well-distributed noncoplanar points; a frame may override world with its own corresponding list. Pixels use top-left origin. Calibration assumes rectified footage, square pixels, centered principal point and fixed focal length. Unknown lens distortion or changing focal length is not recovered.

Run python scripts/camera_recovery.py manifest.json poses.json --scene original-scene.json --scene-output recovered-scene.json. This produces an editable per-frame camera position, look target, up vector and field of view. The output uses the calibrated image dimensions and recovered FPS; it replaces prior camera animation, retaining independent focus/aperture settings. Render settings may be adjusted afterward. Work one shot at a time; existing multi-shot scenes are rejected.

Optional video tracking: use --video footage.mp4 with manifest calibration, world, initialPixels and frameCount. This tracks the supplied landmark projections from frame zero using forward/backward optical flow and solves a pose for each frame. It requires integer CFR footage and static, visible landmark geometry; it does not redetect lost features, handle shot cuts, solve unknown scale, estimate arbitrary camera intrinsics, or identify people. Failure stops instead of fabricating a path. Only use original or authorized footage.

Ground-truth tests verify the recovered position, direction, pixel projection, outlier rejection and editable timeline. They use synthetic point correspondences; live video tracking and real footage accuracy require separate validation.
