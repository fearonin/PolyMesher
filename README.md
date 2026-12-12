# 🧩 PolyMesher

**PolyMesher** is a powerful, open-source desktop tool designed to manage, validate, and export flashcards for Anki. It completely eliminates tabulation errors, prevents duplicate words, and allows you to stage your cards using custom Note Types before importing them into Anki.

Built with **Python** and **PySide6**, PolyMesher is cross-platform, portable, and features a beautiful dark/light theme.

## ✨ Features

- **Multi-Profile Support:** Keep your personal decks, your friend's decks, and your alt accounts completely isolated in separate folders.
- **Anki Note Types:** Create custom Note Types and define their fields manually (no complex Anki imports needed).
- **Visual Node Linker:** A drag-and-drop node graph to link your Note Types to specific Spaces or Sources (Source overrides Space).
- **Visual Card Editor:** Toggle between Raw Text and a Visual Grid. Instantly highlights missing fields (Red) or extra tabs (Orange).
- **Smart Export Normalization:** Automatically merges overflow columns into the last field or truncates them, ensuring Anki receives perfect tab-separated data.
- **Duplicate Filtering:** Choose to filter duplicates by Category, Globally, or not at all.
- **Full Cards Database:** Optionally save the entire card content (not just the first word) into space-level databases for future export/import.
- **Portable & Safe:** All JSON writes are atomic (crash-safe). App data is stored right next to the executable.

## 📸 Screenshots

**Main Workspace & Raw Text Editor**
(<a href="screenshots/main_ui.png" target="_blank">
  <img src="screenshots/main_ui.png" alt="Card Editor" width="800">
</a>)

**Visual Card Editor (Catches Missing Tabs & Overflow)**
(<a href="screenshots/card_editor.png" target="_blank">
  <img src="screenshots/card_editor.png" alt="Card Editor" width="800">
</a>)

**Node-Based Note Type Linker**
(<a href="screenshots/node_linker.png" target="_blank">
  <img src="screenshots/node_linker.png" alt="Card Editor" width="800">
</a>)

## 🚀 Getting Started (For Users)

1. Go to the **Releases** page and download the latest `PolyMesher.exe`.
2. Put the `.exe` in a folder where you want to keep your data (e.g., `E:\Apps\PolyMesher\`).
3. Run the app. It will automatically create a `Profiles` folder next to the `.exe`.
4. Go to **File -> Switch Profile** to create a new profile for yourself or friends.
5. Start adding Spaces, Categories, and Sources!

## 🛠️ Building from Source (For Developers)

Ensure you have Python 3.10+ installed.

```bash
# Clone the repository
git clone https://github.com/fearonin/PolyMesher.git
cd PolyMesher

# Create a virtual environment
python -m venv .venv
# Windows
.venv\Scripts\activate
# macOS/Linux
source .venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Run the app
python main.py
```

To build the standalone `.exe`:
```bash
pip install pyinstaller
pyinstaller PolyMesher.spec
```

## 📱 The Poly Ecosystem

**PolyMesher** is your desktop command center for Anki preparation. But how do you capture words when you are away from your PC?

Meet **[AnEn](https://github.com/fearonin/AnEn)** — the seamless Android vocabulary saver.

### Why use both?
*   **PolyMesher (Desktop):** The heavy lifter. It catches AI-generated formatting errors, ensures exact tab alignments, manages custom Note Types, and exports flawless `.txt` files for Anki.
*   **AnEn (Mobile):** The field worker. It provides a non-intrusive overlay on your Android phone to quickly save words while reading books, browsing, or using e-readers.

**The Workflow:**
1. Capture words on the go using **AnEn** on your Android device.
2. Export the file and transfer it to your PC.
3. Import the file into **PolyMesher** to validate structures, check for duplicate words, and visually edit your cards.
4. Export the final, perfectly formatted file and drop it straight into Anki.

## 📄 License

This project is licensed under the **GNU General Public License v3.0 (GPL-3.0)**. See the `LICENSE` file for more details.

## 🤝 Credits

Created and maintained by **fearonin**.
*Built with [PySide6](https://wiki.qt.io/Qt_for_Python).*