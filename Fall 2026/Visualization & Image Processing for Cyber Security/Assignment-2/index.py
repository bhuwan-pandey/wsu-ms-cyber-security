
"""
So, there are total 4 available effects:
    original -- Original camera footage :D
    tracking -- Green bounding boxes around detected moving objects
    foreground -- Cleaned foreground mask
    activity -- Accumulated motion heatmap

Examples:
    To generate all four panels,
    python index.py video1.mov

    Process a specific section of the video,
    python index.py video1.mov --start-from 8880 --duration 120

    Generate only tracking and foreground,
    python index.py video1.mov --effects tracking,foreground

    Change panel arrangement/order,
    python index.py video1.mov \
        --effects original,tracking,foreground,activity \
        --order activity,original,tracking,foreground

    Adjust scene-change sensitivity,
    python index.py video1.mov --scene-threshold 18

Obvious requirements:
    pip install opencv-python numpy
"""

import argparse
from pathlib import Path
import cv2
import numpy as np

# each effect has a unique codename and codenames are easier to remember and read than numeric indexes, and numeric aliases are retained for convenience and compatibility.
EFFECTS = {
    "original": 1,
    "tracking": 2,
    "foreground": 3,
    "activity": 4,
}
INDEX_TO_EFFECT = {
    str(index): name
    for name, index in EFFECTS.items()
}

# CLI argument parsing
def parse_effect_list(value):
    # convert a comma-separated effect list into python names. e.g. "activity,original,tracking,foreground" becomes ["activity", "original", "tracking", "foreground"]
    if not value:
        raise argparse.ArgumentTypeError(
            "Select at least one effect."
        )
    selected = []
    for raw_name in value.split(","):
        name = raw_name.strip().lower()
        # convert numeric aliases into their corresponding codenames.
        name = INDEX_TO_EFFECT.get(name, name)
        if name not in EFFECTS:
            raise argparse.ArgumentTypeError(
                f"Unknown effect '{raw_name}'. "
                f"Available: {', '.join(EFFECTS)}"
            )
        if name in selected:
            raise argparse.ArgumentTypeError(
                f"Effect '{name}' selected more than once."
            )
        selected.append(name)
    return selected

def parse_order(value):
    # convert a comma separated effect order into python names. e.g. "activity,original,tracking,foreground" becomes ["activity", "original", "tracking", "foreground"]
    if not value:
        return None
    ordered = []
    for raw_name in value.split(","):
        name = raw_name.strip().lower()
        name = INDEX_TO_EFFECT.get(name, name)
        if name not in EFFECTS:
            raise argparse.ArgumentTypeError(
                f"Unknown effect '{raw_name}'."
            )
        if name in ordered:
            raise argparse.ArgumentTypeError(
                f"Effect '{name}' appears more than once."
            )
        ordered.append(name)
    return ordered

# self explanatory
def parse_arguments():
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument(
        "video",
        type=Path,
        help="Input video file"
    )
    parser.add_argument(
        "--start-from",
        "--start",
        type=float,
        default=0,
        dest="start_from",
        help="Starting position in seconds"
    )
    parser.add_argument(
        "--duration",
        "--seconds",
        type=float,
        default=None,
        help="Duration to process in seconds"
    )
    parser.add_argument(
        "--effects",
        type=parse_effect_list,
        default=list(EFFECTS),
        help="Comma-separated effect codenames"
    )
    parser.add_argument(
        "--order",
        type=parse_order,
        default=None,
        help="Panel arrangement using effect codenames"
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("output"),
        help="Output directory"
    )
    parser.add_argument(
        "--width",
        type=int,
        default=640,
        help="Width of each panel"
    )
    parser.add_argument(
        "--sample-fps",
        type=float,
        default=3.0,
        help="Processing and output sampling rate"
    )
    parser.add_argument(
        "--history",
        type=int,
        default=150,
        help="MOG2 background history"
    )
    parser.add_argument(
        "--var-threshold",
        type=float,
        default=32,
        help="MOG2 variance threshold"
    )
    parser.add_argument(
        "--min-area",
        type=int,
        default=30,
        help="Minimum foreground component area"
    )
    parser.add_argument(
        "--heat-decay",
        type=float,
        default=0.995,
        help="Heatmap persistence per processed frame"
    )
    parser.add_argument(
        "--scene-threshold",
        type=float,
        default=12,
        help="Pixel-change threshold for scene-change detection"
    )
    args = parser.parse_args()
    # basic sanity checks prevent confusing errors later :)
    if args.start_from < 0:
        parser.error("--start-from cannot be negative.")
    if args.duration is not None and args.duration <= 0:
        parser.error("--duration must be greater than zero.")
    if args.width < 64:
        parser.error("--width must be at least 64.")
    if args.sample_fps <= 0:
        parser.error("--sample-fps must be greater than zero.")
    if args.min_area < 1:
        parser.error("--min-area must be at least 1.")
    if not 0 <= args.heat_decay <= 1:
        parser.error("--heat-decay must be between 0 and 1.")
    if args.scene_threshold <= 0:
        parser.error("--scene-threshold must be greater than zero.")
    # if an order is supplied, it must contain exactly the effects selected by --effects. No missing or extra panels.
    if args.order is not None:
        if (
            len(args.order) != len(args.effects)
            or set(args.order) != set(args.effects)
        ):
            parser.error(
                "--order must contain every selected effect "
                "exactly once."
            )
        args.effects = args.order
    return args

def open_video(video_path):
    # open the video file and return the VideoCapture object, FPS, width, and height.
    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        raise RuntimeError(
            f"Cannot open input video: {video_path}"
        )
    fps = cap.get(cv2.CAP_PROP_FPS)
    width = cap.get(cv2.CAP_PROP_FRAME_WIDTH)
    height = cap.get(cv2.CAP_PROP_FRAME_HEIGHT)
    # some video files do not expose valid FPS metadata and thus, 15 FPS is our fallback for the supplied video.
    if not fps or not np.isfinite(fps):
        fps = 15.0
    if not width or not height:
        cap.release()
        raise RuntimeError(
            "Unable to determine video dimensions."
        )
    return cap, fps, int(width), int(height)

def create_video_writer(output_path, fps, dimensions):
    # create an OpenCV VideoWriter for the output video. The output is always MP4 with H.264 encoding.
    writer = cv2.VideoWriter(
        str(output_path),
        cv2.VideoWriter_fourcc(*"mp4v"),
        fps,
        dimensions
    )
    if not writer.isOpened():
        raise RuntimeError(
            f"Cannot create output video: {output_path}"
        )
    return writer

def resize_frame(frame, width, height):
    # resize the frame to the specified width and height using INTER_AREA interpolation, which is generally best for downscaling.
    return cv2.resize(
        frame,
        (width, height),
        interpolation=cv2.INTER_AREA
    )

def create_background_model(args):
    """
    Create the MOG2 background subtractor. MOG2 maintains a statistical model of the background.
    Pixels that differ sufficiently from that model are classified as foreground.
    detectShadows=True enables shadow detection. opencv typically represents shadows with an intermediate mask
    value, which we remove later using a binary threshold.
    """
    return cv2.createBackgroundSubtractorMOG2(
        history=args.history,
        varThreshold=args.var_threshold,
        detectShadows=True
    )

# our scene/camera change detection is a simple heuristic that compares the current frame to the previous frame. 
# and if the average absolute pixel difference exceeds a threshold, we assume the camera has moved or the scene has changed.
def detect_scene_change(current_gray, previous_gray, threshold):
    if previous_gray is None:
        return False, 0.0
    difference = float(
        np.mean(
            cv2.absdiff(
                current_gray,
                previous_gray
            )
        )
    )
    return difference > threshold, difference

# the foreground processing
def clean_foreground_mask(gray, background_model, kernel, min_area):
    # background subtraction.
    raw_mask = background_model.apply(gray)
    # MOG2 can mark shadows with an intermediate pixel value. Keeping only values above 200 removes those shadow pixels.
    mask = cv2.threshold(
        raw_mask,
        200,
        255,
        cv2.THRESH_BINARY
    )[1]
    # opening = erosion followed by dilation, which is useful for removing small isolated foreground noise.
    mask = cv2.morphologyEx(
        mask,
        cv2.MORPH_OPEN,
        kernel
    )
    # closing = dilation followed by erosion and helps reconnect nearby pixels and fill small holes.
    mask = cv2.morphologyEx(
        mask,
        cv2.MORPH_CLOSE,
        kernel,
        iterations=2
    )
    # connected components identify separate foreground regions. Each component has its own bounding rectangle and area.
    component_count, component_labels, stats, _ = (
        cv2.connectedComponentsWithStats(mask)
    )

    clean_mask = np.zeros_like(mask)
    boxes = []

    # component zero is the background, so start at one.
    for component in range(1, component_count):
        x = int(stats[component, cv2.CC_STAT_LEFT])
        y = int(stats[component, cv2.CC_STAT_TOP])
        w = int(stats[component, cv2.CC_STAT_WIDTH])
        h = int(stats[component, cv2.CC_STAT_HEIGHT])
        area = int(stats[component, cv2.CC_STAT_AREA])
        # ignoring tiny components because they are usually noise or shadows. The min_area parameter is user configurable though ;)
        if area < min_area:
            continue
        # preserve only accepted components in the clean mask
        clean_mask[component_labels == component] = 255
        boxes.append((x, y, w, h))
    return clean_mask, boxes

def foreground_is_unreliable(clean_mask, foreground_limit=0.45):
    """
    Check whether too much of the image is classified as foreground. Because when a camera moves, a large portion of the image may suddenly
    become foreground. Such a mask is not useful for object detection. So we temporarily suppress it instead of drawing hundreds of
    meaningless boxes.
    """
    foreground_ratio = (
        np.count_nonzero(clean_mask) / clean_mask.size
    )
    return foreground_ratio > foreground_limit

# our effect 1. the original effect, or shall we say "original effecto" :D
def render_original(frame):
    # return a copy of the original frame. simple as that
    return frame.copy()


# effect 2. tracking effect, which draws green rectangles around detected foreground components.
def render_tracking(frame, boxes):
    tracking_frame = frame.copy()
    for x, y, w, h in boxes:
        cv2.rectangle(
            tracking_frame,
            (x, y),
            (x + w, y + h),
            (0, 255, 0),
            2
        )
    return tracking_frame

# effect 3. foreground effect, which converts the binary foreground mask into a three channel image. VideoWriter expects a color frame in our output pipeline, so we convert it to BGR.
def render_foreground(clean_mask):
    return cv2.cvtColor(
        clean_mask,
        cv2.COLOR_GRAY2BGR
    )

# our final participant, effect 4. the activity heatmap effect, which accumulates motion over time and visualizes it as a color coded heatmap.
def update_activity_heatmap(heat, clean_mask, paused, decay):
    # gradually reduce older activity.
    heat *= decay
    if not paused and np.any(clean_mask):
        # convert the binary mask into floating point intensity.
        current_activity = clean_mask.astype(np.float32) / 255.0
        # preserve the stronger value between old and new activity.
        heat = np.maximum(
            heat,
            current_activity
        )
        # slight blur creates smoother heatmap regions.
        heat = cv2.GaussianBlur(
            heat,
            (0, 0),
            2.0
        )
    return heat

# render the accumulated heatmap as a color overlay on the original frame.
def render_activity(frame, heat):
    heat_u8 = np.clip(
        heat * 255,
        0,
        255
    ).astype(np.uint8)
    heat_color = cv2.applyColorMap(
        heat_u8,
        cv2.COLORMAP_JET
    )
    return cv2.addWeighted(
        frame,
        0.55,
        heat_color,
        0.45,
        0
    )

# efffect generation is separated from video layout and composition. This allows us to generate only the effects requested by the user, which avoids unnecessary rendering work.
def generate_effects(
    frame,
    clean_mask,
    boxes,
    heat,
    selected_effects
):
    panels = {}
    if "original" in selected_effects:
        panels["original"] = render_original(frame)
    if "tracking" in selected_effects:
        panels["tracking"] = render_tracking(
            frame,
            boxes
        )
    if "foreground" in selected_effects:
        panels["foreground"] = render_foreground(
            clean_mask
        )
    if "activity" in selected_effects:
        panels["activity"] = render_activity(
            frame,
            heat
        )
    return panels

# the video layout/composition is separated from effect generation. This allows us to arrange the selected effects in any order and layout without changing the effect generation code ;)
def get_layout(panel_count):
    if panel_count == 1:
        return 1, 1
    if panel_count == 2:
        return 2, 1
    return 2, 2

# the final video frame is composed of the selected effect panels arranged in a grid. The order of the panels is determined by the order of the effects in the 'effects' list.
def compose_video_frame(panels, effects, width, height):
    columns, rows = get_layout(len(effects))
    blank = np.zeros(
        (height, width, 3),
        dtype=np.uint8
    )
    canvas_rows = []
    for row in range(rows):
        row_panels = []
        for col in range(columns):
            panel_index = row * columns + col
            if panel_index < len(effects):
                effect_name = effects[panel_index]
                row_panels.append(
                    panels[effect_name]
                )
            else:
                row_panels.append(blank)
        canvas_rows.append(
            np.hstack(row_panels)
        )
    if rows == 1:
        return canvas_rows[0]
    return np.vstack(canvas_rows)

def main():
    args = parse_arguments()
    cap, source_fps, source_width, source_height = open_video(
        args.video
    )
    stride = max(
        1,
        round(source_fps / args.sample_fps)
    )
    output_fps = source_fps / stride
    start_frame = int(
        round(args.start_from * source_fps)
    )
    end_frame = None
    if args.duration is not None:
        end_frame = start_frame + int(
            round(args.duration * source_fps)
        )
    cap.set(
        cv2.CAP_PROP_POS_FRAMES,
        start_frame
    )
    # all panels use the same dimensions.
    panel_width = args.width
    panel_height = round(
        panel_width * source_height / source_width
    )
    columns, rows = get_layout(
        len(args.effects)
    )
    output_dimensions = (
        columns * panel_width,
        rows * panel_height
    )
    # initialize the output directory and video writer. The output is always MP4 with H.264 encoding
    args.output.mkdir(
        parents=True,
        exist_ok=True
    )
    output_path = (
        args.output
        / f"{args.video.stem}_output.mp4"
    )
    writer = create_video_writer(
        output_path,
        output_fps,
        output_dimensions
    )
    background_model = create_background_model(args)
    kernel = cv2.getStructuringElement(
        cv2.MORPH_ELLIPSE,
        (3, 3)
    )
    # initialize scene-change detection state. previous_gray is None for the first frame, which means no scene change is detected on the first frame
    previous_gray = None
    # moving=True means the camera/scene appears to be changing
    moving = False
    # number of consecutive stable frames after a scene change
    stable = 0
    # number of frames to suppress after the camera settles
    settling = 6
    # initialize the activity heatmap. The heatmap is a floating point array that accumulates motion over time. It is reset to zero whenever a scene change is detected
    heat = np.zeros(
        (panel_height, panel_width),
        dtype=np.float32
    )
    processed = 0
    source_frame_index = start_frame
    print()
    print("Starting video processing...")
    print(f"Input: {args.video}")
    print(f"Effects: {', '.join(args.effects)}")
    print(f"Sampling rate: {output_fps:.2f} FPS")
    print(f"Starting at: {args.start_from:.2f} seconds")
    print()
    try:
        while True:
            # stop once the requested duration is reached
            if (
                end_frame is not None
                and source_frame_index >= end_frame
            ):
                break
            # grab() advances the video without fully decoding the frame into a NumPy image. We use it to skip frames efficiently :P
            ok = cap.grab()
            if not ok:
                break
            current_index = source_frame_index
            source_frame_index += 1
            # only retrieve frames at our selected sample interval
            if (
                (current_index - start_frame) % stride
                != 0
            ):
                continue
            ok, frame = cap.retrieve()
            if not ok:
                break
            # every processing component receives the same size
            frame = resize_frame(
                frame,
                panel_width,
                panel_height
            )
            # prepare grayscale frame for background subtraction and scene-change detection. The Gaussian blur reduces small pixel fluctuations caused by compression and image noise
            gray = cv2.GaussianBlur(
                cv2.cvtColor(
                    frame,
                    cv2.COLOR_BGR2GRAY
                ),
                (5, 5),
                0
            )
            # detect camera/scene changes
            scene_changed, difference = detect_scene_change(
                gray,
                previous_gray,
                args.scene_threshold
            )
            previous_gray = gray
            if scene_changed:
                moving = True
                stable = 0
                # clear the heatmap immediately when a scene change is detected
                heat.fill(0)
            elif moving:
                stable += 1
                # once the image has remained stable for three sampled frames, rebuild the background model for the new camera angle or scene
                if stable >= 3:
                    background_model = create_background_model(
                        args
                    )
                    moving = False
                    settling = 6
            # extract foreground
            clean_mask, boxes = clean_foreground_mask(
                gray,
                background_model,
                kernel,
                args.min_area
            )
            # check whether the current frame should be considered "paused" due to camera movement, settling, or unreliable foreground detection. if paused, we discard the foreground mask and bounding boxes for this frame
            paused = (
                moving
                or settling > 0
                or foreground_is_unreliable(clean_mask)
            )
            if settling > 0 and not moving:
                settling -= 1
            if paused:
                # discard unreliable detections.
                clean_mask[:] = 0
                boxes = []
            # update activity heatmap with the current frame's foreground mask. The heatmap is a floating point array that accumulates motion over time. It is reset to zero whenever a scene change is detected
            heat = update_activity_heatmap(
                heat,
                clean_mask,
                paused,
                args.heat_decay
            )
            # generate selected visualization panels
            panels = generate_effects(
                frame,
                clean_mask,
                boxes,
                heat,
                args.effects
            )
            # assemble and write final video frame
            output_frame = compose_video_frame(
                panels,
                args.effects,
                panel_width,
                panel_height
            )
            writer.write(output_frame)
            processed += 1
    finally:
        # always release resources, even if processing fails
        cap.release()
        writer.release()
    # processing summary
    processed_seconds = (
        processed / output_fps
        if output_fps
        else 0
    )
    print()
    print("=" * 55)
    print("PROCESSING COMPLETE")
    print("=" * 55)
    print(f"Output: {output_path}")
    print(f"Effects: {', '.join(args.effects)}")
    print(
        f"Resolution: "
        f"{output_dimensions[0]}x{output_dimensions[1]}"
    )
    print(f"Output FPS: {output_fps:.3f}")
    print(f"Processed frames: {processed}")
    print(
        f"Source start: "
        f"{args.start_from:.2f} seconds"
    )
    print(
        f"Output duration: "
        f"{processed_seconds:.2f} seconds"
    )
    print("=" * 55)

if __name__ == "__main__":
    main()
