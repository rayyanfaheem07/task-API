"""
PDF Report Generation Service (A8)
Queries the SQLite database (tasks.db), calculates summary metrics (total, completed, pending tasks),
and generates a professional PDF report saved under the reports/ folder using ReportLab.
"""

import os
import sqlite3
import datetime
from typing import List, Dict, Any

from reportlab.lib.pagesizes import letter
from reportlab.lib import colors
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    HRFlowable,
)
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_LEFT


def get_sqlite_db_path() -> str:
    """
    Resolves the absolute path to the SQLite tasks.db database file.
    Uses SQLITE_DB_PATH environment variable if configured, otherwise defaults to tasks.db in project root.
    """
    return os.getenv(
        "SQLITE_DB_PATH",
        os.path.join(os.path.dirname(os.path.abspath(__file__)), "tasks.db")
    )


def fetch_task_data_from_db() -> Dict[str, Any]:
    """
    Queries tasks.db for all task records.
    Calculates summary statistics:
    - total_tasks
    - completed_tasks
    - pending_tasks
    
    Returns structured data dictionary containing summary metrics and task items.
    """
    db_path = get_sqlite_db_path()
    
    # Connect to SQLite database
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    try:
        cur = conn.cursor()
        # Fetch all tasks ordered by ID
        cur.execute("SELECT id, title, done FROM tasks ORDER BY id ASC;")
        rows = cur.fetchall()
        
        tasks: List[Dict[str, Any]] = []
        completed_count = 0
        
        for row in rows:
            is_done = bool(row["done"])
            if is_done:
                completed_count += 1
            tasks.append({
                "id": row["id"],
                "title": row["title"],
                "done": is_done,
                "status": "Completed" if is_done else "Pending"
            })
            
        total_count = len(tasks)
        pending_count = total_count - completed_count
        
        return {
            "total_tasks": total_count,
            "completed_tasks": completed_count,
            "pending_tasks": pending_count,
            "tasks": tasks
        }
    finally:
        conn.close()


def generate_task_report(job_id: str) -> str:
    """
    Generates a professional PDF report for task management metrics and detailed task list.
    
    1. Ensures target 'reports/' output directory exists.
    2. Queries SQLite database for task records and summary statistics.
    3. Formats document with ReportLab (Title, Date/Time, Summary Table, Tasks Table).
    4. Saves output PDF file at reports/report_<job_id>.pdf.
    
    :param job_id: Unique background job identifier string.
    :return: Relative file path to generated PDF (e.g. 'reports/report_<job_id>.pdf').
    """
    # 1. Ensure target reports directory exists
    reports_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "reports")
    os.makedirs(reports_dir, exist_ok=True)
    
    filename = f"report_{job_id}.pdf"
    full_pdf_path = os.path.join(reports_dir, filename)
    relative_pdf_path = os.path.join("reports", filename).replace("\\", "/")

    # 2. Fetch dataset & metrics from SQLite
    data = fetch_task_data_from_db()
    gen_time = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")

    # 3. Setup ReportLab Document & Styles
    doc = SimpleDocTemplate(
        full_pdf_path,
        pagesize=letter,
        rightMargin=36,
        leftMargin=36,
        topMargin=36,
        bottomMargin=36
    )

    styles = getSampleStyleSheet()

    # Custom styles
    title_style = ParagraphStyle(
        name="ReportTitle",
        parent=styles["Heading1"],
        fontName="Helvetica-Bold",
        fontSize=24,
        leading=28,
        textColor=colors.HexColor("#1A365D"),
        alignment=TA_LEFT,
        spaceAfter=4
    )

    meta_style = ParagraphStyle(
        name="ReportMeta",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=10,
        leading=14,
        textColor=colors.HexColor("#4A5568"),
        spaceAfter=12
    )

    section_header_style = ParagraphStyle(
        name="SectionHeader",
        parent=styles["Heading2"],
        fontName="Helvetica-Bold",
        fontSize=14,
        leading=18,
        textColor=colors.HexColor("#2B6CB0"),
        spaceBefore=12,
        spaceAfter=8
    )

    cell_style = ParagraphStyle(
        name="TableCell",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=10,
        leading=13,
        textColor=colors.HexColor("#2D3748")
    )

    cell_bold = ParagraphStyle(
        name="TableCellBold",
        parent=cell_style,
        fontName="Helvetica-Bold"
    )

    cell_completed = ParagraphStyle(
        name="CellCompleted",
        parent=cell_style,
        fontName="Helvetica-Bold",
        textColor=colors.HexColor("#276749")
    )

    cell_pending = ParagraphStyle(
        name="CellPending",
        parent=cell_style,
        fontName="Helvetica-Bold",
        textColor=colors.HexColor("#C05621")
    )

    story = []

    # Title & Metadata
    story.append(Paragraph("Task Report", title_style))
    story.append(Paragraph(f"Generated Date/Time: {gen_time} | Job ID: {job_id}", meta_style))
    story.append(HRFlowable(width="100%", thickness=1.5, color=colors.HexColor("#CBD5E0"), spaceAfter=14))

    # Summary Statistics Table
    story.append(Paragraph("Executive Summary", section_header_style))
    
    summary_data = [
        [
            Paragraph("Metric", cell_bold),
            Paragraph("Count", cell_bold)
        ],
        [Paragraph("Total Tasks", cell_style), Paragraph(str(data["total_tasks"]), cell_bold)],
        [Paragraph("Completed Tasks", cell_style), Paragraph(str(data["completed_tasks"]), cell_completed)],
        [Paragraph("Pending Tasks", cell_style), Paragraph(str(data["pending_tasks"]), cell_pending)]
    ]

    summary_table = Table(summary_data, colWidths=[200, 150])
    summary_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#EDF2F7")),
        ("ALIGN", (0, 0), (-1, -1), "LEFT"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E0")),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
    ]))
    story.append(summary_table)
    story.append(Spacer(1, 16))

    # Detailed Tasks Table
    story.append(Paragraph("Detailed Task Breakdown", section_header_style))

    task_table_data = [
        [
            Paragraph("ID", cell_bold),
            Paragraph("Title", cell_bold),
            Paragraph("Status", cell_bold)
        ]
    ]

    if data["tasks"]:
        for task in data["tasks"]:
            st_style = cell_completed if task["done"] else cell_pending
            task_table_data.append([
                Paragraph(str(task["id"]), cell_style),
                Paragraph(task["title"], cell_style),
                Paragraph(task["status"], st_style)
            ])
    else:
        task_table_data.append([
            Paragraph("-", cell_style),
            Paragraph("No task items found in database", cell_style),
            Paragraph("-", cell_style)
        ])

    tasks_table = Table(task_table_data, colWidths=[50, 360, 130])
    tasks_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1A365D")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("ALIGN", (0, 0), (-1, -1), "LEFT"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#E2E8F0")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F7FAFC")]),
        ("TOPPADDING", (0, 0), (-1, -1), 7),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
    ]))

    # Override header column paragraph colors for white background header
    header_title_style = ParagraphStyle(
        name="HeaderTitle",
        parent=cell_bold,
        textColor=colors.white
    )
    task_table_data[0] = [
        Paragraph("ID", header_title_style),
        Paragraph("Title", header_title_style),
        Paragraph("Status", header_title_style)
    ]
    tasks_table = Table(task_table_data, colWidths=[50, 360, 130])
    tasks_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1A365D")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E0")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F7FAFC")]),
        ("TOPPADDING", (0, 0), (-1, -1), 7),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
    ]))

    story.append(tasks_table)

    # Build PDF Document
    doc.build(story)

    return relative_pdf_path
