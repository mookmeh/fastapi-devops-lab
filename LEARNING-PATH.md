# ดูโปรเจกต์ทำงานตั้งแต่ deploy จนถึง rollback

โปรเจกต์นี้ใช้ Windows เครื่องเดียวเป็นเครื่องปลายทาง รัน pipeline, API, Prometheus และ Grafana OSS ในเครื่องทั้งหมด GitHub Private ใช้เก็บโค้ดพร้อม[ผลการทดลอง](docs/verification.md) เจ้าของเครื่องเป็นคนสั่งให้ pipeline ทำงาน

## เริ่มจากดูผลลัพธ์

เปิด PowerShell ในโฟลเดอร์โปรเจกต์ ถ้ามี `.venv` ที่ติดตั้งแพ็กเกจแล้ว ใช้คำสั่งเดียว

```powershell
.\.venv\Scripts\python.exe scripts/demo.py
```

ครั้งแรกโปรแกรมจะดาวน์โหลดเครื่องมือ monitoring ฟรีมาไว้ในเครื่อง รอจนแสดงลิงก์ dashboard จากนั้นเปิด [ประกาศ](http://127.0.0.1:8000/notice), [รหัสรุ่นที่กำลังรัน](http://127.0.0.1:8000/version) และ [กราฟ](http://127.0.0.1:3000/d/notice-api) ถ้าจะหยุด ให้กด Ctrl+C ใน PowerShell หน้าต่างนี้ [ขั้นติดตั้งสำหรับเครื่องใหม่](README.md)

## ทดลองด้วยการเปลี่ยนประกาศหนึ่งบรรทัด

1. จด release ID ปัจจุบันจาก `/version` แล้วแก้ข้อความใน `app/notice.txt` บันทึกเป็น UTF-8
2. เปิด PowerShell อีกหน้าต่างในโฟลเดอร์เดียวกัน รัน `.\.venv\Scripts\python.exe scripts/pipeline.py` ตัว pipeline จะทดสอบการกู้ระบบในพอร์ตทดสอบแยก ก่อนส่งรุ่นที่ต้องการขึ้นพอร์ต 8000
3. กลับไปดู `/version` กับ `/notice` รหัสรุ่นผูกกับเนื้อหาของโค้ดและไฟล์ประกาศ จึงตรวจสอบได้ว่ารุ่นที่ใช้งานอยู่เปลี่ยนตามข้อความของคุณ
4. เปิด Grafana ดู Request rate, Server errors และ p95 response time ระบบนับเฉพาะ request ของผู้ใช้ที่เรียก `GET /notice` เพื่อแยก traffic จาก healthcheck
5. เปิด [ชุดซ้อม](scripts/local.py) ตาม log ที่มีคำว่า `restored` แล้วดูว่าเหตุใดรุ่นที่ตอบ HTTP 200 ยังถูกย้อนกลับได้ อ่าน [smoke test](tests/test_api.py) ที่กำหนดว่า JSON ต้องมีฟิลด์ `notice`

## ตามรอยเครื่องมือ

| คำถาม | จุดที่ตรวจ |
| --- | --- |
| คำขอไปถึงแอปหรือยัง | [บทพื้นฐานเรื่อง HTTP และ access log](LESSON-01.md) |
| รู้ได้อย่างไรว่ารุ่นกู้กลับทำงานได้จริง | เปรียบเทียบ digest ก่อนและหลังเรียก [release controller](scripts/release.py) พร้อมผล HTTP tests |
| dashboard แยกผู้ใช้เจอ HTTP 503 กับระบบ monitoring ล่มได้อย่างไร | เทียบกราฟ Server errors กับ Prometheus scrape availability ใน [dashboard](monitoring/dashboards/notice.json) |
| GitHub Actions จะเรียก pipeline เดียวกันได้อย่างไร | อ่าน runner labels และคำสั่งใน [ตัวอย่าง workflow](examples/github-actions/local-release.yml) ตัวอย่างนี้เก็บไว้สำหรับศึกษา การทดลองจริงรันในเครื่อง |
| ถ้าย้ายไป Linux container โปรแกรมอยู่ตรงไหน | เปิด [Dockerfile](Dockerfile) แล้วใช้ `docker compose exec api sh`, `pwd`, `id` และ `ls -l /srv/app` เมื่อมี Linux Docker Engine |

ตอนอธิบายในสัมภาษณ์ ให้เปิดผล run หนึ่งครั้ง เล่าว่าผู้ใช้จะได้รับข้อมูลผิดตรงไหน healthcheck ตรวจพบอะไร และหลักฐานใดยืนยันว่าหลัง rollback แอปส่งประกาศได้อีกครั้ง
