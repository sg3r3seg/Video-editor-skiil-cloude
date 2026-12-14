<div dir="rtl">

# Video Editor | Claude Skill

סקיל ל-Claude שעורך סרטונים. מעלים סרטון, כותבים מה רוצים, ומקבלים קובץ ערוך.

- ✂️ חיתוך שקטים
- 📱 התאמה ל-9:16 לטיקטוק, Reels ו-Shorts
- 🔊 איזון עוצמת הסאונד
- 💬 כתוביות בעברית
- 🎞️ פירוק סרטון לשכבות על ציר זמן

## התקנה

שולחים ל-Claude את ההודעה:

</div>

```
תתקין לי את הסקיל Video Editor מהקישור https://github.com/sg3r3seg/Video-editor-skiil-cloude
תארוז אותו כסקיל בשם video-editor ותציג לי אותו לשמירה.
```

<div dir="rtl">

ב-Claude Code מעתיקים את הקבצים לתיקייה `~/.claude/skills/video-editor`.

## דרישות

FFmpeg ו-Python. להצגת ציר זמן צריך Pillow. לתמלול אוטומטי צריך `faster-whisper` וגישה לרשת. בלי זה אפשר לצרף קובץ SRT או את הטקסט.

</div>
