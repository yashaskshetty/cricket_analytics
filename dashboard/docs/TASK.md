# TASK.md

# CPIS Development Instructions

Version: 2.0

Last Updated: August 2026

---

# Purpose

This document defines how CPIS should be developed.

It serves as the implementation guide for every AI assistant and developer working on the project.

Always follow this document before writing or modifying code.

---

# Development Objective

Build CPIS into a premium cricket analytics platform.

The final product should feel comparable in quality, usability, and polish to:

- Cricbuzz
- CREX
- CricViz
- ESPN Cricinfo StatsGuru
- SofaScore
- TradingView

The objective is NOT to copy these products.

The objective is to create an original analytics platform with commercial-grade quality.

---

# Source of Truth

Always read the following documents before implementing any feature.

1. AI_CONTEXT.md
2. UX_BLUEPRINT.md
3. TECHNICAL_ARCHITECTURE.md
4. CURRENT_PROGRESS.md
5. TASK.md

If there is a conflict:

UX Blueprint takes precedence over implementation.

Architecture takes precedence over convenience.

Never ignore these documents.

---

# Development Order

Build the project in the following sequence.

Phase 1

✅ Data Pipeline

Completed

---

Phase 2

✅ Analytics Engine

Completed

---

Phase 3

Premium Dashboard

Current Phase

Build Order

1. Home Dashboard Version 2

2. Player Profile

3. Team Dashboard

4. Venue Dashboard

5. Match Dashboard

6. Head-to-Head Dashboard

7. Phase Analytics

8. Season Analytics

9. Comparison Dashboard

10. AI Assistant

Do not skip ahead.

Finish each page completely before starting the next.

---

# Implementation Rules

Always reuse existing analytics modules.

Never duplicate business logic.

Create reusable visualization components.

Create reusable UI components.

Keep the architecture modular.

Maintain separation of concerns.

Business logic must never be inside Streamlit pages.

Visualization code must remain inside visualization modules.

Use helper functions instead of repeated code.

---

# UI Guidelines

Follow UX_BLUEPRINT.md exactly.

Every page should contain:

Page Header

↓

KPI Strip

↓

Hero Visualization

↓

Insight Card

↓

Secondary Visualizations

↓

Tables

↓

Detailed Analytics

Do not create pages with random chart placement.

Every visualization must answer a cricket question.

---

# Visualization Standards

Use Plotly.

Maintain one consistent Plotly theme.

Avoid default Plotly colors.

Use a premium dark theme.

Use consistent spacing.

Use consistent typography.

Prefer meaningful charts over decorative charts.

---

# Coding Standards

Follow PEP8.

Use descriptive function names.

Keep functions small.

Avoid nested logic.

Document complex functions.

Reuse utility modules.

Avoid hardcoded paths.

Prefer configuration over constants.

---

# File Management

You are allowed to:

Create new files.

Create new folders.

Modify existing files.

Move code into reusable modules.

Update imports.

Refactor existing code.

Remove obsolete code if no longer used.

Do not remove working functionality.

---

# Before Making Changes

Always explain:

What will be implemented.

Why it is needed.

Which files will change.

Which new files will be created.

Any risks involved.

---

# After Implementation

Always provide:

Implementation summary.

List of modified files.

List of new files.

Reason for every change.

Testing instructions.

Known limitations.

Wait for approval before continuing.

---

# Review Checklist

Before marking any feature complete verify:

✓ UI follows UX Blueprint.

✓ Analytics are correct.

✓ No duplicate code.

✓ Reusable components used.

✓ Imports cleaned.

✓ Performance acceptable.

✓ No broken pages.

✓ No console errors.

✓ Responsive layout.

✓ Professional appearance.

---

# Success Criteria

CPIS should:

Feel like a commercial analytics product.

Demonstrate strong software engineering.

Provide meaningful cricket insights.

Maintain a premium user experience.

Remain modular and maintainable.

Be suitable as a flagship portfolio project.

---

# End of Task Document