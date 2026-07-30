# JT BCA Inter-College Fest 2026 - AI-Powered Registration Chatbot

A Flask-based web chatbot for **JT BCA College, Gadag, Karnataka**, built for the
Inter-College Fest 2026. It lets students browse events, register with automatic
College ID card verification (OCR), ask FAQs, and chat with a locally-running
AI Assistant powered by **Llama 3.2** via **Ollama**.

---

## Table of Contents

- [Features](#features)
- [Tech Stack](#tech-stack)
- [Project Structure](#project-structure)
- [Prerequisites](#prerequisites)
- [Installation](#installation)
- [Running the App](#running-the-app)
- [Usage Guide](#usage-guide)
- [API Endpoints](#api-endpoints)
- [Configuration](#configuration)
- [Database Schema](#database-schema)
- [Troubleshooting](#troubleshooting)
- [Notes & Limitations](#notes--limitations)
- [License](#license)

---

## Features

- **Event Catalog** — Browse Cultural, Technical, Sports & Games, and Creative
  events grouped by category; search any event by name.
- **Student Registration** — Collects student details, lets students select
  one or more events via an interactive chip-based selector, and validates
  mobile number / email / year of study.
- **ID Card Verification (OCR)** — Uploaded College ID card images are scanned
  using Tesseract OCR (`pytesseract`) and fuzzy-matched against the entered
  name and college to verify the student before saving the registration.
- **SQLite Storage** — Verified registrations are stored in a local SQLite
  database (`jt_bca_fest_2026.db`) with an auto-generated Registration ID
  (e.g. `JTBCA2026-1001`).
- **FAQ Module** — Rule-based answers to common questions, with automatic
  fallback to the Llama 3.2 model for questions not in the FAQ list.
- **AI Assistant Chat** — Free-text, multi-turn conversation grounded in the
  fest's context (college info, events, contact details), powered by a
  locally running Llama 3.2 model via Ollama.
- **Responsive UI** — Built with Bootstrap 5 and Font Awesome, organized into
  tabs: Events, Register, FAQ, AI Assistant, and About/Contact.

---

## Tech Stack

| Component   | Technology                         |
|-------------|--------------------------------------|
| Backend     | Python 3.12+, Flask                 |
| Frontend    | HTML5, Bootstrap 5, vanilla JS      |
| Database    | SQLite3                             |
| OCR         | Tesseract-OCR, pytesseract, Pillow  |
| AI Model    | Llama 3.2 (via Ollama, local)       |
| HTTP Client | requests                            |

---

## Project Structure
