# Gesture-Based Virtual Whiteboard

A premium virtual drawing application in Python that uses a webcam feed to track hand gestures and lets you draw on a digital canvas. Built with **OpenCV**, **MediaPipe**, and **NumPy**.

## Features

- **Real-Time Hand Tracking**: Uses MediaPipe to track hand landmarks and draw a futuristic hand skeleton.
- **Selection Mode (Cursor & Clicking)**:
  - Raise both **Index and Middle fingers** to enter Selection Mode.
  - Move the cursor on the screen to hover.
  - **Pinch/bring your index and middle fingers together** (distance < 40 pixels) to register a **Click** to select colors, select the eraser, or clear the canvas.
- **Drawing Mode**:
  - Raise **only the Index finger** to draw.
- **Eraser Mode**:
  - Select `ERASER` from the header menu to wipe clean parts of your drawings.
- **Clear Canvas**:
  - Click `CLEAR` to reset the entire drawing canvas.
- **Mirroring Support**: Mirroring is applied automatically for intuitive movement.
- **Premium UI Overlays**: Transparent glassmorphic header and status indicators displaying modes, active colors, brush size, etc.

---

## Getting Started

### Prerequisites
- Python 3.7+
- A working webcam/camera

### Setup Instructions

1. **Navigate to the project directory**:
   ```bash
   cd "C:\Users\Ayush Srivastava\.gemini\antigravity-ide\scratch\gesture-whiteboard"
   ```

2. **Create a virtual environment (optional but recommended)**:
   ```bash
   python -m venv venv
   # On Windows:
   .\venv\Scripts\activate
   ```

3. **Install Dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

4. **Run the Application**:
   ```bash
   python whiteboard.py
   ```

---

## Gestures Reference

| Gesture | Description | Action |
| --- | --- | --- |
| **Index & Middle Fingers UP (Separated)** | Moves selection cursor around the screen | Hover / Navigate |
| **Index & Middle Fingers UP (Pinched)** | Index and middle finger tips close together | Click / Select Tool |
| **Index Finger UP (Middle DOWN)** | Draws lines on the screen | Paint / Draw |
| **Other Finger Combinations** | Inactive/Standby | Stops drawing / cursor |

- Press **ESC** on your keyboard while focusing the OpenCV window to exit the application.
