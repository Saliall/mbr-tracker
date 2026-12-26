# Integrated Labs 0.3.0-beta.1-ux.integrated-labs.1

- Strategy Lab base f8e3c31e5f4f8a1fd588f1a86153c9951ad50c6c.
- Range Lab base c05104594a5ab2c6330f867e477c68c7a49138f1; original Astra 3c3b5614d5738ecf393cd2a9a218b83537579ca8; verified Astra 8cc5dd8749df91b910b17e4241625795fe985e46, fast-forwarded into development/range-lab.
- Merge conflicts limited to RangeLab.tsx and rangeLabUI.ts; preserved shared matrixClasses for Strategy and all verified Astra helpers for Range.
- Isolated existing MBRTrackerRangeLab profile reused to preserve both SQLite libraries and tracker catalogue; no update channel changes, no trainer.
- Before merge: Qt RU 1366, EN 1024, RU geometry 1920 and 1024; 34 Python and 32 JS checks. Original native screenshots in docs/range-lab/screenshots-astra.
- Integrated Windows job builds a separate EXE, runs both native workflows, and exercises both routes in packaged Qt core scenario. Pending actual acceptance.
