# ดูโปรเจกต์ทำงานตั้งแต่ deploy จนถึง rollback

โปรเจกต์นี้มีแอป Python เล็ก ๆ ที่ส่งประกาศให้ผู้ใช้ ถ้าเข้าใจว่า request หนึ่งครั้งเดินทางจากผู้ใช้ไปถึงโค้ดและไปปรากฏบนกราฟอย่างไร ก็จะเล่าได้ว่าเครื่องมือแต่ละตัวมีไว้ทำอะไร

## ไล่จากโค้ด Python ที่คุ้นเคย

1. เปิด [FastAPI](app/main.py) แล้วหา `get_notice()` เมื่อผู้ใช้เรียก `GET /notice` ฟังก์ชันนี้อ่านไฟล์ประกาศแล้วส่งข้อความกลับในฟิลด์ `notice` ลองเทียบกับสิ่งที่ [HTTP test](tests/test_api.py) ตรวจ ฝั่งผู้ใช้พึ่งพาชื่อฟิลด์นี้
2. อ่าน [Dockerfile](Dockerfile) จากบนลงล่าง จะเห็น Python, การติดตั้งไลบรารี, การคัดลอกโค้ด และคำสั่งเปิดเซิร์ฟเวอร์ ทั้งหมดเป็นวิธีสร้าง **image** ส่วน **container** คือ instance ที่กำลังรันจาก image นั้น
3. เปิด [Compose](compose.yaml) แล้วหาสามชื่อ `api`, `prometheus` และ `grafana` ทั้งสามใช้เครือข่ายเดียวกัน Prometheus จึงอ่าน `api:8000/metrics` ได้ และ Grafana ถาม Prometheus เพื่อวาดกราฟ พอร์ต `127.0.0.1:8000` มีไว้ให้ผู้ใช้บนเครื่องปลายทางเข้าถึง API
4. อ่านชื่อแต่ละขั้นใน [GitHub Actions](.github/workflows/release.yml) ตัว workflow สร้าง image หนึ่งครั้งแล้วนำ image เดิมไปทดสอบและ deploy ถึง staging ซึ่งเป็นสภาพแวดล้อมทดลองชั่วคราว การใช้ image เดิมช่วยยืนยันว่ารุ่นที่ deploy คือรุ่นเดียวกับที่ทดสอบ
5. ดู [รุ่นที่ตั้งใจทำให้เสีย](tests/fixtures/bad_notice.py) แล้วทายว่าจะเกิดอะไรเมื่อ API ตอบ 200 แต่ส่ง `message` กลับมาแทน `notice` จากนั้นดู [การซ้อม rollback](scripts/drill.py) และ [ขั้นตอนย้อนรุ่น](scripts/release.py) เพื่อหาว่าขั้นตอนไหนตรวจพบปัญหาและตรวจอย่างไรว่ารุ่นเดิมกลับมาให้บริการแล้ว
6. เปิด [กราฟของผู้ใช้](monitoring/dashboards/notice.json) เพื่อดูว่าคนเรียก API ช้าหรือพบข้อผิดพลาดไหม แล้วเปิด [กราฟของ Prometheus](monitoring/dashboards/scrapes.json) เพื่อดูว่าระบบวัดผลยังเก็บข้อมูลได้กี่ตัวอย่างต่อรอบ [ผลที่ทดสอบแล้ว](docs/verification.md)

## ทดลอง API และกราฟบน Windows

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
| จะเห็นได้อย่างไรว่ารุ่นที่ผ่านการทดสอบคือรุ่นที่ขึ้น staging | ดูการตั้ง tag ด้วย commit SHA และการตรวจ `/version` ใน [workflow](.github/workflows/release.yml) งานบน GitHub ถูกตั้งให้ข้ามไว้จนกว่าเจ้าของ repo จะเลือกเปิด |
| ถ้าย้ายไป Linux container โปรแกรมอยู่ตรงไหน | เปิด [Dockerfile](Dockerfile) แล้วใช้ `docker compose exec api sh`, `pwd`, `id` และ `ls -l /srv/app` เมื่อมี Linux Docker Engine |

ตอนอธิบายในสัมภาษณ์ ให้เปิดผล run หนึ่งครั้ง เล่าว่าผู้ใช้จะได้รับข้อมูลผิดตรงไหน healthcheck ตรวจพบอะไร และหลักฐานใดยืนยันว่าหลัง rollback แอปส่งประกาศได้อีกครั้ง
