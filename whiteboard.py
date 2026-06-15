#!/usr/bin/env python3
"""
Gesture-Based Virtual Whiteboard
--------------------------------
An interactive virtual canvas application that tracks hand gestures 
using MediaPipe Hands and draws on the screen in real-time.

Features:
- Hand tracking and landmark detection
- Two-finger Selection Mode (cursor & clicking by pinching index + middle)
- Single-finger Drawing Mode (index finger)
- Premium UI with semi-transparent glassmorphic header and status panel
- Eraser tool and Clear Canvas button
- Smooth lines using previous-frame interpolation
- Mirroring support for intuitive drawing
- Graceful camera fallback and error handling
"""

import cv2
import numpy as np
import time
import os
from datetime import datetime
import subprocess

try:
    import mediapipe.python.solutions.hands as mp_hands
    import mediapipe.python.solutions.drawing_utils as mp_draw
except ImportError:
    import mediapipe as mp
    mp_hands = mp.solutions.hands
    mp_draw = mp.solutions.drawing_utils

# --- DESIGN PARAMETERS & CONSTANTS ---
# Window settings
WIDTH = 1280
HEIGHT = 720
WINDOW_NAME = "Virtual Gesture Whiteboard"

# Header UI styling
HEADER_HEIGHT = 120
HEADER_COLOR = (24, 24, 27)  # Zinc-900 (Dark Slate Grey in RGB -> BGR is similar)
HEADER_ALPHA = 0.85

# Button definition list
# BGR Colors
COLOR_RED = (59, 59, 239)      # Vivid Red
COLOR_GREEN = (74, 222, 128)   # Lime Green
COLOR_BLUE = (249, 115, 22)    # Electric Blue
COLOR_YELLOW = (34, 211, 238)  # Bright Cyan/Yellowish
COLOR_ERASER = (113, 113, 122) # Zinc-500 Grey
COLOR_CLEAR = (239, 68, 68)    # Red-500
COLOR_SAVE = (235, 161, 52)    # Gold/Orange

buttons = [
    {"name": "RED", "color": COLOR_RED, "x1": 30, "x2": 150, "y1": 25, "y2": 95, "type": "color"},
    {"name": "GREEN", "color": COLOR_GREEN, "x1": 180, "x2": 300, "y1": 25, "y2": 95, "type": "color"},
    {"name": "BLUE", "color": COLOR_BLUE, "x1": 330, "x2": 450, "y1": 25, "y2": 95, "type": "color"},
    {"name": "YELLOW", "color": COLOR_YELLOW, "x1": 480, "x2": 600, "y1": 25, "y2": 95, "type": "color"},
    {"name": "ERASER", "color": COLOR_ERASER, "x1": 630, "x2": 780, "y1": 25, "y2": 95, "type": "eraser"},
    {"name": "CLEAR", "color": COLOR_CLEAR, "x1": 810, "x2": 960, "y1": 25, "y2": 95, "type": "clear"},
    {"name": "SAVE", "color": COLOR_SAVE, "x1": 990, "x2": 1140, "y1": 25, "y2": 95, "type": "save"},
]

# Drawing thicknesses
BRUSH_THICKNESS = 8
ERASER_THICKNESS = 60

# MediaPipe configuration
MIN_DETECTION_CONFIDENCE = 0.85
MIN_TRACKING_CONFIDENCE = 0.80


def draw_header_ui(img, current_tool, current_color):
    """Draws a premium header UI with semi-transparent background and buttons."""
    # 1. Draw semi-transparent header background (glassmorphism effect)
    overlay = img.copy()
    cv2.rectangle(overlay, (0, 0), (WIDTH, HEADER_HEIGHT), HEADER_COLOR, cv2.FILLED)
    cv2.addWeighted(overlay, HEADER_ALPHA, img, 1 - HEADER_ALPHA, 0, img)

    # 2. Add header divider/border
    cv2.line(img, (0, HEADER_HEIGHT), (WIDTH, HEADER_HEIGHT), (63, 63, 70), 1)

    # 3. Draw buttons
    for btn in buttons:
        x1, y1, x2, y2 = btn["x1"], btn["y1"], btn["x2"], btn["y2"]
        name = btn["name"]
        btn_color = btn["color"]

        # Check if button is selected
        is_selected = False
        if btn["type"] == "color" and current_tool == "brush" and current_color == btn_color:
            is_selected = True
        elif btn["type"] == "eraser" and current_tool == "eraser":
            is_selected = True

        # Draw button border/fill
        if is_selected:
            # Active button: draw with thick border and glow
            cv2.rectangle(img, (x1, y1), (x2, y2), btn_color, cv2.FILLED)
            cv2.rectangle(img, (x1 - 4, y1 - 4), (x2 + 4, y2 + 4), (255, 255, 255), 2)
            text_color = (255, 255, 255) if btn["type"] == "eraser" else (24, 24, 27)
        else:
            # Inactive button: outline style
            cv2.rectangle(img, (x1, y1), (x2, y2), btn_color, 2)
            # Subtle background fill
            btn_overlay = img.copy()
            cv2.rectangle(btn_overlay, (x1, y1), (x2, y2), btn_color, cv2.FILLED)
            cv2.addWeighted(btn_overlay, 0.15, img, 0.85, 0, img)
            text_color = btn_color

        # Draw button label text
        font = cv2.FONT_HERSHEY_SIMPLEX
        font_scale = 0.65
        thickness = 2
        text_size = cv2.getTextSize(name, font, font_scale, thickness)[0]
        text_x = x1 + (x2 - x1 - text_size[0]) // 2
        text_y = y1 + (y2 - y1 + text_size[1]) // 2
        
        cv2.putText(img, name, (text_x, text_y), font, font_scale, text_color, thickness, cv2.LINE_AA)

    # Add quick info text on the right
    cv2.putText(img, "ESC to Quit", (WIDTH - 110, 70), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (161, 161, 170), 1, cv2.LINE_AA)


def draw_status_panel(img, mode_text, current_tool, current_color):
    """Draws a premium status box in the bottom left corner."""
    panel_w, panel_h = 280, 100
    panel_x, panel_y = 20, HEIGHT - panel_h - 20

    # Draw semi-transparent background
    overlay = img.copy()
    cv2.rectangle(overlay, (panel_x, panel_y), (panel_x + panel_w, panel_y + panel_h), (24, 24, 27), cv2.FILLED)
    cv2.addWeighted(overlay, 0.85, img, 0.15, 0, img)

    # Draw status panel borders
    cv2.rectangle(img, (panel_x, panel_y), (panel_x + panel_w, panel_y + panel_h), (63, 63, 70), 1)

    # Prepare status texts
    mode_color = (74, 222, 128) if mode_text == "DRAWING" else ((96, 165, 250) if mode_text == "SELECTION" else (161, 161, 170))
    tool_name = "Eraser" if current_tool == "eraser" else "Paint Brush"
    
    cv2.putText(img, f"MODE: {mode_text}", (panel_x + 15, panel_y + 30), cv2.FONT_HERSHEY_SIMPLEX, 0.55, mode_color, 2, cv2.LINE_AA)
    cv2.putText(img, f"TOOL: {tool_name}", (panel_x + 15, panel_y + 55), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (228, 228, 231), 1, cv2.LINE_AA)
    
    # Draw small color dot representing active color
    if current_tool == "brush":
        cv2.putText(img, "COLOR:", (panel_x + 15, panel_y + 80), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (228, 228, 231), 1, cv2.LINE_AA)
        cv2.circle(img, (panel_x + 95, panel_y + 75), 7, current_color, cv2.FILLED)
    else:
        cv2.putText(img, "SIZE: 60px", (panel_x + 15, panel_y + 80), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (228, 228, 231), 1, cv2.LINE_AA)


def get_fingers_up_state(hand_landmarks):
    """
    Returns an array of 5 integers (0 or 1) indicating if each finger is raised.
    Order: [Thumb, Index, Middle, Ring, Pinky]
    """
    fingers = []

    # 1. Thumb tip (4) vs base/IP joints (3/2). Simple horizontal check on X coordinate
    # For mirrored/standard orientation, we check if landmark 4 is above landmark 2
    if hand_landmarks.landmark[4].y < hand_landmarks.landmark[2].y:
        fingers.append(1)
    else:
        fingers.append(0)

    # 2. Index finger tip (8) vs Index PIP (6)
    if hand_landmarks.landmark[8].y < hand_landmarks.landmark[6].y:
        fingers.append(1)
    else:
        fingers.append(0)

    # 3. Middle finger tip (12) vs Middle PIP (10)
    if hand_landmarks.landmark[12].y < hand_landmarks.landmark[10].y:
        fingers.append(1)
    else:
        fingers.append(0)

    # 4. Ring finger tip (16) vs Ring PIP (14)
    if hand_landmarks.landmark[16].y < hand_landmarks.landmark[14].y:
        fingers.append(1)
    else:
        fingers.append(0)

    # 5. Pinky finger tip (20) vs Pinky PIP (18)
    if hand_landmarks.landmark[20].y < hand_landmarks.landmark[18].y:
        fingers.append(1)
    else:
        fingers.append(0)

    return fingers


def save_whiteboard(canvas, current_frame):
    """
    Saves the drawing on a clean white canvas and the live feed capture.
    Creates a 'saves' directory if it doesn't exist.
    Opens the directory in File Explorer.
    """
    saves_dir = os.path.join(os.getcwd(), "saves")
    if not os.path.exists(saves_dir):
        os.makedirs(saves_dir)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    
    # 1. Clean White Whiteboard version
    white_bg = np.ones((HEIGHT, WIDTH, 3), dtype=np.uint8) * 255
    canvas_gray = cv2.cvtColor(canvas, cv2.COLOR_BGR2GRAY)
    _, mask_inv = cv2.threshold(canvas_gray, 20, 255, cv2.THRESH_BINARY_INV)
    mask_inv = cv2.cvtColor(mask_inv, cv2.COLOR_GRAY2BGR)
    
    # Apply drawing to white background
    white_board_drawing = cv2.bitwise_and(white_bg, mask_inv)
    white_board_drawing = cv2.bitwise_or(white_board_drawing, canvas)
    
    white_board_path = os.path.join(saves_dir, f"whiteboard_{timestamp}.png")
    cv2.imwrite(white_board_path, white_board_drawing)

    # 2. Combined frame version
    combined_path = os.path.join(saves_dir, f"capture_{timestamp}.png")
    cv2.imwrite(combined_path, current_frame)

    print(f"[INFO] Saved drawing to: {white_board_path}")
    print(f"[INFO] Saved capture to: {combined_path}")

    # Open directory in File Explorer
    try:
        if os.name == 'nt':
            os.startfile(saves_dir)
        else:
            subprocess.Popen(['explorer', os.path.abspath(saves_dir)])
    except Exception as e:
        print(f"[WARNING] Could not open explorer: {e}")

    return white_board_path


def main():
    print("[INFO] Starting Virtual Whiteboard...")
    print("[INFO] Initializing Webcam...")
    
    # Initialize Camera
    cap = cv2.VideoCapture(0)
    if not cap.isOpened():
        print("[ERROR] Could not open webcam. Please verify camera connections and permissions.")
        print("[INFO] Press enter to exit.")
        input()
        return

    # Force 1280x720 resolution
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, WIDTH)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, HEIGHT)

    # Create Drawing Canvas
    canvas = np.zeros((HEIGHT, WIDTH, 3), dtype=np.uint8)

    # Initialize MediaPipe Hand Detector
    hands = mp_hands.Hands(
        max_num_hands=1,
        min_detection_confidence=MIN_DETECTION_CONFIDENCE,
        min_tracking_confidence=MIN_TRACKING_CONFIDENCE
    )

    # Hand skeleton styling
    hand_landmark_style = mp_draw.DrawingSpec(color=(255, 105, 180), thickness=2, circle_radius=3)
    hand_connection_style = mp_draw.DrawingSpec(color=(255, 255, 255), thickness=1)

    # Drawing state variables
    current_color = COLOR_RED
    current_tool = "brush"
    prev_x, prev_y = 0, 0
    mode_text = "STANDBY"
    show_saved_feedback_until = 0

    print("[SUCCESS] Whiteboard loaded. Press 'ESC' in the window to quit.")

    while cap.isOpened():
        success, frame = cap.read()
        if not success:
            print("[WARNING] Frame capture failed. Retrying...")
            continue

        # 1. Mirror and flip the frame for natural interactive layout
        frame = cv2.flip(frame, 1)

        # 2. Extract frame details and convert to RGB for MediaPipe processing
        rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        results = hands.process(rgb_frame)

        # Hand detection present
        if results.multi_hand_landmarks:
            for hand_landmarks in results.multi_hand_landmarks:
                # Draw high-fidelity skeleton landmarks on screen
                mp_draw.draw_landmarks(
                    frame, 
                    hand_landmarks, 
                    mp_hands.HAND_CONNECTIONS,
                    hand_landmark_style,
                    hand_connection_style
                )

                # Get landmark coordinate list
                lm_list = []
                for id, lm in enumerate(hand_landmarks.landmark):
                    cx, cy = int(lm.x * WIDTH), int(lm.y * HEIGHT)
                    lm_list.append((cx, cy))

                if len(lm_list) > 20:
                    # Index tip and Middle tip coordinates
                    x1, y1 = lm_list[8]
                    x2, y2 = lm_list[12]

                    # Check fingers status
                    fingers = get_fingers_up_state(hand_landmarks)

                    # --- MODE SELECTION ---
                    # SELECTION MODE: Index and Middle finger are both raised
                    if fingers[1] == 1 and fingers[2] == 1:
                        mode_text = "SELECTION"
                        prev_x, prev_y = 0, 0  # Reset drawing anchor point

                        # Visual indicator for selection
                        # Draw line and connection circle between index and middle
                        cx, cy = (x1 + x2) // 2, (y1 + y2) // 2
                        cv2.line(frame, (x1, y1), (x2, y2), (255, 255, 255), 2)
                        
                        # Distance check for clicking/choosing
                        dist = np.hypot(x2 - x1, y2 - y1)
                        if dist < 40:
                            # Pinch/Click gesture registered
                            cv2.circle(frame, (cx, cy), 15, (255, 255, 255), cv2.FILLED)
                            
                            # Check if click is inside the header menu region
                            if cy < HEADER_HEIGHT:
                                for btn in buttons:
                                    if btn["x1"] <= cx <= btn["x2"]:
                                        if btn["type"] == "color":
                                            current_color = btn["color"]
                                            current_tool = "brush"
                                            print(f"[INFO] Selected Color: {btn['name']}")
                                        elif btn["type"] == "eraser":
                                            current_tool = "eraser"
                                            print("[INFO] Selected Eraser")
                                        elif btn["type"] == "clear":
                                            canvas.fill(0)
                                            # Visual flashing effect to show canvas cleared
                                            frame.fill(255)
                                            print("[INFO] Cleared Canvas")
                                            time.sleep(0.05) # Small pause for flash feedback
                                        elif btn["type"] == "save":
                                            # Save whiteboard images
                                            # Use the blended/overlayed frame so we capture current view
                                            canvas_gray = cv2.cvtColor(canvas, cv2.COLOR_BGR2GRAY)
                                            _, mask_inv = cv2.threshold(canvas_gray, 20, 255, cv2.THRESH_BINARY_INV)
                                            mask_inv = cv2.cvtColor(mask_inv, cv2.COLOR_GRAY2BGR)
                                            
                                            temp_frame = cv2.bitwise_and(frame.copy(), mask_inv)
                                            temp_frame = cv2.bitwise_or(temp_frame, canvas)
                                            
                                            # Draw UI layers for captured image
                                            draw_header_ui(temp_frame, current_tool, current_color)
                                            draw_status_panel(temp_frame, mode_text, current_tool, current_color)
                                            
                                            save_whiteboard(canvas, temp_frame)
                                            show_saved_feedback_until = time.time() + 1.5
                                            time.sleep(0.15) # Prevent multiple rapid triggers
                        else:
                            # Selection cursor (not clicked)
                            cv2.circle(frame, (cx, cy), 12, (239, 68, 68), 2)
                            cv2.circle(frame, (cx, cy), 4, (239, 68, 68), cv2.FILLED)

                    # DRAWING MODE: Only Index finger is raised
                    elif fingers[1] == 1 and fingers[2] == 0:
                        mode_text = "DRAWING"

                        # Draw brush preview circle
                        if current_tool == "eraser":
                            cv2.circle(frame, (x1, y1), ERASER_THICKNESS // 2, (200, 200, 200), 2)
                        else:
                            cv2.circle(frame, (x1, y1), BRUSH_THICKNESS // 2, current_color, cv2.FILLED)

                        # Drawing logic
                        if prev_x == 0 and prev_y == 0:
                            prev_x, prev_y = x1, y1

                        if current_tool == "eraser":
                            cv2.line(canvas, (prev_x, prev_y), (x1, y1), (0, 0, 0), ERASER_THICKNESS)
                        else:
                            cv2.line(canvas, (prev_x, prev_y), (x1, y1), current_color, BRUSH_THICKNESS)

                        prev_x, prev_y = x1, y1

                    # INACTIVE STATE: Reset variables
                    else:
                        mode_text = "STANDBY"
                        prev_x, prev_y = 0, 0

        else:
            mode_text = "STANDBY"
            prev_x, prev_y = 0, 0

        # 3. Blend Drawing Canvas into the video stream
        # Generate grayscale image of drawing
        canvas_gray = cv2.cvtColor(canvas, cv2.COLOR_BGR2GRAY)
        # Threshold to separate drawings from black canvas
        _, mask_inv = cv2.threshold(canvas_gray, 20, 255, cv2.THRESH_BINARY_INV)
        mask_inv = cv2.cvtColor(mask_inv, cv2.COLOR_GRAY2BGR)

        # Apply mask to original video frame, then merge canvas drawing
        frame = cv2.bitwise_and(frame, mask_inv)
        frame = cv2.bitwise_or(frame, canvas)

        # 4. Render UI Layers (Header & Status Panels)
        draw_header_ui(frame, current_tool, current_color)
        draw_status_panel(frame, mode_text, current_tool, current_color)

        # Draw saved confirmation feedback banner
        if time.time() < show_saved_feedback_until:
            # Draw glowing green border
            cv2.rectangle(frame, (0, 0), (WIDTH, HEIGHT), (74, 222, 128), 8)
            # Draw banner background
            overlay = frame.copy()
            cv2.rectangle(overlay, (WIDTH // 2 - 200, HEIGHT // 2 - 40), (WIDTH // 2 + 200, HEIGHT // 2 + 40), (24, 24, 27), cv2.FILLED)
            cv2.addWeighted(overlay, 0.85, frame, 0.15, 0, frame)
            # Draw banner outline and text
            cv2.rectangle(frame, (WIDTH // 2 - 200, HEIGHT // 2 - 40), (WIDTH // 2 + 200, HEIGHT // 2 + 40), (74, 222, 128), 2)
            cv2.putText(frame, "SAVED TO EXPLORER!", (WIDTH // 2 - 160, HEIGHT // 2 + 10), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (74, 222, 128), 2, cv2.LINE_AA)

        # Show Output
        cv2.imshow(WINDOW_NAME, frame)

        # Check keys
        key = cv2.waitKey(1) & 0xFF
        # Exit condition: ESC key (ASCII 27)
        if key == 27:
            break
        # Save shortcut: 'S' or 's' key
        elif key == ord('s') or key == ord('S'):
            canvas_gray = cv2.cvtColor(canvas, cv2.COLOR_BGR2GRAY)
            _, mask_inv = cv2.threshold(canvas_gray, 20, 255, cv2.THRESH_BINARY_INV)
            mask_inv = cv2.cvtColor(mask_inv, cv2.COLOR_GRAY2BGR)
            
            temp_frame = cv2.bitwise_and(frame.copy(), mask_inv)
            temp_frame = cv2.bitwise_or(temp_frame, canvas)
            
            draw_header_ui(temp_frame, current_tool, current_color)
            draw_status_panel(temp_frame, mode_text, current_tool, current_color)
            
            save_whiteboard(canvas, temp_frame)
            show_saved_feedback_until = time.time() + 1.5

    # Cleanup resources
    cap.release()
    cv2.destroyAllWindows()
    print("[INFO] Application closed successfully.")


if __name__ == "__main__":
    main()
