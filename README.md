# NOTE-FORGE

### Build, Organize, and Forge Your Knowledge.

**NOTE-FORGE** is a single-file Python GUI application for creating, organizing, editing, and exporting structured technical notes as interactive HTML documentation.

Designed with technical documentation and cybersecurity field notes in mind, NOTE-FORGE helps you keep commands, explanations, tips, and reference material organized in one place.

Create your notes in a desktop editor, then export them as a standalone HTML document that you can open in any modern web browser.

---

## ✨ Features

- **Structured Note Management** — Organize content into modules, sections, and individual entries.
- **Rich-Text Editing** — Format content with headings, bold, italic, colors, lists, and custom font sizes.
- **Command Syntax Highlighting** — Highlight commands, flags, IP addresses, strings, comments, and other technical elements.
- **Dynamic Variables** — Define reusable variables such as `$TARGET` or `${IP}` and substitute their values across commands.
- **Interactive HTML Export** — Generate standalone HTML documentation with embedded content and interactive features.
- **Starred Notes** — Mark important entries for quick access.
- **Focus Mode** — View your notes with fewer distractions.
- **Smart Navigation** — Navigate modules, sections, and entries using the generated sidebar and command palette.
- **Live Search and Filtering** — Find relevant content in your exported documentation.
- **Copy Commands** — Copy commands directly from the exported HTML, including commands with substituted variables.
- **Automatic Saving** — Changes are committed live, with autosave when content has changed.
- **Automatic Backups** — Timestamped backups help protect existing notes before they are overwritten.
- **Legacy HTML Import** — Import older NOTE-FORGE-style HTML documents while preserving supported formatting.
- **Single-File Architecture** — The application, editor, HTML template, CSS, JavaScript, and parser are bundled into one Python file.

---

## 🖥️ Installation

### 1. Clone the Repository

```bash
git clone https://github.com/YOUR_USERNAME/NOTE-FORGE.git
```

### 2. Navigate to the Project Directory

```bash
cd NOTE-FORGE
```

### 3. Install Dependencies

Install the required dependency:

```bash
pip install PyQt6
```

Optional dependency for importing older-format HTML files:

```bash
pip install beautifulsoup4
```

---

## 🚀 Usage

### Launch NOTE-FORGE

```bash
python NOTE-FORGE.py
```

You can also open an existing notes file directly:

```bash
python NOTE-FORGE.py notes.html
```

### Create a New Notes Document

1. Launch NOTE-FORGE.
2. Create a new notes file.
3. Enter your document title and subtitle.
4. Define your modules.
5. Add sections and individual entries.
6. Organize your commands, explanations, tags, and notes.
7. Save your document.

### Use Dynamic Variables

Define variables in the Variables panel:

```text
TARGET = 192.168.1.10
PORT = 80
```

Use them inside your commands:

```bash
nmap -sV -p $PORT $TARGET
```

The exported HTML page provides a variable bar where you can change values dynamically. Commands update automatically, and the Copy action copies the substituted command.

---

## 📁 Backup System

NOTE-FORGE includes an automatic backup mechanism to help protect your notes.

- Creates timestamped backups before overwriting existing files.
- Stores backups inside `.NOTE-FORGE-backups/`.
- Keeps the latest 10 backups for each notes file.
- Uses atomic file writes to reduce the risk of incomplete saves.
- Avoids unnecessary backups when saving repeatedly within the configured interval.

---

## 🌐 HTML Export

NOTE-FORGE exports your notes as a standalone HTML document.

The generated document includes:

- Embedded note data.
- Interactive navigation.
- Search and filtering.
- Syntax-highlighted commands.
- Dynamic variable substitution.
- Starred entries.
- Focus mode.
- Copy-to-clipboard functionality.

No separate server or database is required to view the exported documentation.

---

## 🛠️ Built With

- **Python** — Application logic and document processing.
- **PyQt6** — Desktop graphical user interface.
- **HTML5** — Exported documentation structure.
- **CSS3** — Styling and responsive presentation.
- **JavaScript** — Interactive HTML functionality.
- **BeautifulSoup4** — Optional legacy HTML parsing.

---

## 🎯 Use Cases

NOTE-FORGE can be used to organize:

- Cybersecurity and penetration testing notes.
- Red Team and Blue Team documentation.
- Active Directory enumeration references.
- Nmap and network enumeration commands.
- Linux and Windows command references.
- Bug bounty and web application testing notes.
- Technical documentation and personal knowledge bases.

---

## 📌 Project Information

**Project:** NOTE-FORGE  
**Version:** V14  
**Author:** ShahidKhan (ScarSec)  
**Language:** Python  
**Application Type:** Desktop GUI  
**Export Format:** Standalone HTML  

---

## 🤝 Contributions

Suggestions, bug reports, and improvements are welcome.

Feel free to open an issue or submit a pull request.

---

## ⭐ Support

If you find NOTE-FORGE useful, consider giving the repository a star on GitHub.

**NOTE-FORGE — Build, Organize, and Forge Your Knowledge.**
