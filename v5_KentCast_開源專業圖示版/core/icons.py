# -*- coding: utf-8 -*-
"""
KentCast 內建純向量圖示庫（零外部圖片依賴）
採用現代 2px 俐落線條風格，支援高解析度顯示與動態著色（官網深海藍綠 / 亮藍綠 / 印章朱紅）。
"""

from PySide6.QtCore import QByteArray, QSize, Qt
from PySide6.QtGui import QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

SVG_PATHS = {
    "brand": '''
        <rect x="2.5" y="4" width="19" height="14" rx="3" stroke="{color}" stroke-width="2" fill="none"/>
        <circle cx="9.5" cy="11" r="2.8" fill="#c0392b"/>
        <path d="M14.5 9L18 11L14.5 13Z" fill="#2bc4b0"/>
        <path d="M8 21H16" stroke="{color}" stroke-width="2" stroke-linecap="round"/>
    ''',
    "video": '''
        <rect x="2.5" y="6" width="13.5" height="12" rx="2.5" stroke="{color}" stroke-width="2" fill="none"/>
        <path d="M16 10L21.5 7V17L16 14Z" stroke="{color}" stroke-width="2" stroke-linejoin="round" fill="none"/>
    ''',
    "sparkles": '''
        <path d="M12 3L14.2 9.2L20.5 11.5L14.2 13.8L12 20L9.8 13.8L3.5 11.5L9.8 9.2Z" stroke="{color}" stroke-width="2" stroke-linejoin="round" fill="none"/>
        <circle cx="19" cy="5" r="1.2" fill="{color}"/>
    ''',
    "book": '''
        <path d="M4 5.5C4 4.4 4.9 3.5 6 3.5H19V19.5H6C4.9 19.5 4 18.6 4 17.5V5.5Z" stroke="{color}" stroke-width="2" fill="none"/>
        <path d="M4 17C4 15.9 4.9 15 6 15H19" stroke="{color}" stroke-width="2" fill="none"/>
        <path d="M8.5 8H15M8.5 11.5H13.5" stroke="{color}" stroke-width="1.8" stroke-linecap="round"/>
    ''',
    "settings": '''
        <circle cx="12" cy="12" r="3.2" stroke="{color}" stroke-width="2" fill="none"/>
        <path d="M12 2.8V5.2M12 18.8V21.2M4.8 4.8L6.6 6.6M17.4 17.4L19.2 19.2M2.8 12H5.2M18.8 12H21.2M4.8 19.2L6.6 17.4M17.4 6.6L19.2 4.8" stroke="{color}" stroke-width="2" stroke-linecap="round"/>
    ''',
    "monitor": '''
        <rect x="2.5" y="4" width="19" height="13" rx="2" stroke="{color}" stroke-width="2" fill="none"/>
        <path d="M8.5 20.5H15.5M12 17V20.5" stroke="{color}" stroke-width="2" stroke-linecap="round"/>
    ''',
    "eye": '''
        <path d="M2 12C4.5 7.2 8 5.5 12 5.5C16 5.5 19.5 7.2 22 12C19.5 16.8 16 18.5 12 18.5C8 18.5 4.5 16.8 2 12Z" stroke="{color}" stroke-width="2" fill="none"/>
        <circle cx="12" cy="12" r="3" stroke="{color}" stroke-width="2" fill="none"/>
    ''',
    "mic": '''
        <rect x="9" y="3" width="6" height="10.5" rx="3" stroke="{color}" stroke-width="2" fill="none"/>
        <path d="M5.5 11.5C5.5 15.1 8.4 18 12 18C15.6 18 18.5 15.1 18.5 11.5M12 18V21.5M9 21.5H15" stroke="{color}" stroke-width="2" stroke-linecap="round" fill="none"/>
    ''',
    "refresh": '''
        <path d="M20 12A8 8 0 1 1 17.5 6.2" stroke="{color}" stroke-width="2" stroke-linecap="round" fill="none"/>
        <path d="M20 4V9H15" stroke="{color}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" fill="none"/>
    ''',
    "record": '''
        <circle cx="12" cy="12" r="8.5" stroke="{color}" stroke-width="2" fill="none"/>
        <circle cx="12" cy="12" r="4.6" fill="{color}"/>
    ''',
    "stop": '''
        <rect x="5.5" y="5.5" width="13" height="13" rx="2.5" fill="{color}"/>
    ''',
    "flag": '''
        <path d="M6 21V4M6 4H18.5L15.8 9L18.5 14H6" stroke="{color}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" fill="none"/>
    ''',
    "bolt": '''
        <path d="M13 2.5L4.5 13.5H11.5L10.5 21.5L19.5 10.5H12.5L13 2.5Z" stroke="{color}" stroke-width="2" stroke-linejoin="round" fill="none"/>
    ''',
    "folder": '''
        <path d="M3 6.5C3 5.4 3.9 4.5 5 4.5H9.5L11.5 7H19C20.1 7 21 7.9 21 9V17.5C21 18.6 20.1 19.5 19 19.5H5C3.9 19.5 3 18.6 3 17.5V6.5Z" stroke="{color}" stroke-width="2" stroke-linejoin="round" fill="none"/>
    ''',
    "film": '''
        <rect x="3" y="4.5" width="18" height="15" rx="2" stroke="{color}" stroke-width="2" fill="none"/>
        <path d="M7.5 4.5V19.5M16.5 4.5V19.5M3 9.5H7.5M3 14.5H7.5M16.5 9.5H21M16.5 14.5H21" stroke="{color}" stroke-width="1.8"/>
    ''',
    "play": '''
        <path d="M7 5L19 12L7 19V5Z" fill="{color}" stroke="{color}" stroke-width="1.5" stroke-linejoin="round"/>
    ''',
    "globe": '''
        <circle cx="12" cy="12" r="9" stroke="{color}" stroke-width="2" fill="none"/>
        <ellipse cx="12" cy="12" rx="4" ry="9" stroke="{color}" stroke-width="1.8" fill="none"/>
        <path d="M3.5 9.5H20.5M3.5 14.5H20.5" stroke="{color}" stroke-width="1.8"/>
    ''',
    "file_text": '''
        <path d="M6 3.5H14.5L18.5 7.5V20.5H6V3.5Z" stroke="{color}" stroke-width="2" stroke-linejoin="round" fill="none"/>
        <path d="M14.5 3.5V7.5H18.5M9 12H15.5M9 15.5H15.5M9 8.5H11.5" stroke="{color}" stroke-width="1.8" stroke-linecap="round"/>
    ''',
    "copy": '''
        <rect x="9" y="9" width="11" height="11" rx="2" stroke="{color}" stroke-width="2" fill="none"/>
        <path d="M5 15H4.5C3.7 15 3 14.3 3 13.5V4.5C3 3.7 3.7 3 4.5 3H13.5C14.3 3 15 3.7 15 4.5V5" stroke="{color}" stroke-width="2" stroke-linecap="round" fill="none"/>
    ''',
    "arrow_right": '''
        <path d="M4.5 12H19.5M13.5 6L19.5 12L13.5 18" stroke="{color}" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" fill="none"/>
    ''',
    "cpu": '''
        <rect x="6" y="6" width="12" height="12" rx="2" stroke="{color}" stroke-width="2" fill="none"/>
        <rect x="9.5" y="9.5" width="5" height="5" rx="1" fill="{color}"/>
        <path d="M9 2.5V6M15 2.5V6M9 18V21.5M15 18V21.5M2.5 9H6M2.5 15H6M18 9H21.5M18 15H21.5" stroke="{color}" stroke-width="1.8" stroke-linecap="round"/>
    ''',
    "cloud": '''
        <path d="M6.8 18.5H17.5C19.7 18.5 21.5 16.8 21.5 14.6C21.5 12.6 20 11 18 10.8C17.3 7.4 14.3 5 10.8 5C6.8 5 3.5 8.2 3.5 12.2C3.5 12.4 3.5 12.6 3.5 12.8C2.6 13.5 2 14.6 2 15.8C2 17.3 3.2 18.5 4.8 18.5H6.8Z" stroke="{color}" stroke-width="2" stroke-linejoin="round" fill="none"/>
    ''',
    "key": '''
        <circle cx="8" cy="14.5" r="4" stroke="{color}" stroke-width="2" fill="none"/>
        <path d="M11 11.5L19.5 3M16.5 6L19 8.5M14 8.5L16.5 11" stroke="{color}" stroke-width="2" stroke-linecap="round"/>
    ''',
    "check": '''
        <path d="M4.5 12.5L9.5 17.5L19.5 6.5" stroke="{color}" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" fill="none"/>
    ''',
    "rotate": '''
        <rect x="4" y="6" width="10" height="14" rx="2" stroke="{color}" stroke-width="2" fill="none"/>
        <path d="M17.5 7.5A5.5 5.5 0 0 1 20 12.5M17.5 7.5H20.5M17.5 7.5V4.5" stroke="{color}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" fill="none"/>
    ''',
    "save": '''
        <path d="M5 4H16.5L20 7.5V19C20 19.6 19.6 20 19 20H5C4.4 20 4 19.6 4 19V5C4 4.4 4.4 4 5 4Z" stroke="{color}" stroke-width="2" fill="none"/>
        <path d="M8 4V9H15V4M7.5 20V13.5H16.5V20" stroke="{color}" stroke-width="1.8" fill="none"/>
    ''',
    "info": '''
        <circle cx="12" cy="12" r="9" stroke="{color}" stroke-width="2" fill="none"/>
        <path d="M12 11V16.5" stroke="{color}" stroke-width="2" stroke-linecap="round"/>
        <circle cx="12" cy="7.5" r="1.2" fill="{color}"/>
    ''',
}


def make_icon(name, color="#1e2b33", size=22):
    body = SVG_PATHS.get(name, SVG_PATHS["info"]).replace("{color}", color)
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24">{body}</svg>'
    renderer = QSvgRenderer(QByteArray(svg.encode("utf-8")))
    dpr = 2
    pm = QPixmap(size * dpr, size * dpr)
    pm.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pm)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    renderer.render(painter)
    painter.end()
    pm.setDevicePixelRatio(dpr)
    return QIcon(pm)


def make_pixmap(name, color="#1e2b33", size=28):
    return make_icon(name, color, size).pixmap(QSize(size, size))
