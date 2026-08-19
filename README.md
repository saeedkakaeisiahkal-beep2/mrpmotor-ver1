# موتور MRP زرکام — سیستم جامع برنامه‌ریزی تولید و کنترل موجودی چند-سازمانی

بازسازی و توسعه‌ی حرفه‌ای فایل اکسل `Zarkam_MRP_Engine_v16` (۳۱ شیت) به یک اپلیکیشن وب
کامل، چند-سازمانی (Multi-tenant)، با موتور MRP واقعی و اتصال دوطرفه‌ی کنترل موجودی به
برنامه‌ریزی تولید.

## ساختار پروژه

```
mrp-app/
  backend/           FastAPI + SQLAlchemy + JWT Auth
    app/
      core/          تنظیمات، دیتابیس، امنیت، Multi-tenancy
      models/        ۲۵ مدل داده (materials, mrp, advanced, production, dashboard, daily, ...)
      schemas/       Pydantic schemas
      api/routes/    ۸ فایل route - ۳۷ endpoint
      services/      ۱۵ سرویس محاسباتی (موتور MRP و همه ماژول‌های وابسته)
      scripts/
    requirements.txt
    Dockerfile
  frontend/          React + Vite + Tailwind (RTL فارسی، فونت Vazirmatn)
    src/
      pages/          ۱۵ صفحه
      components/
      context/        AuthContext (JWT)
      api/            axios client
    Dockerfile
    nginx.conf
  excel-source/       مخزن اصلی اکسل (clone شده، فقط مرجع)
  docker-compose.yml
```

## اجرا (توسعه محلی)

### بک‌اند
```bash
cd backend
pip install -r requirements.txt
uvicorn app.main:app --reload
# روی http://localhost:8000 بالا می‌آید؛ مستندات API: /docs
```

### فرانت‌اند
```bash
cd frontend
npm install
npm run dev
# روی http://localhost:5173 بالا می‌آید و به‌طور خودکار به بک‌اند proxy می‌شود
```

### اجرا با Docker
```bash
docker-compose up --build
# فرانت‌اند: http://localhost
# بک‌اند: http://localhost:8000
```

## جریان کار (Workflow)

1. **ثبت‌نام سازمان**: صفحه‌ی ورود → «ثبت‌نام سازمان جدید» → یک `Organization` مستقل ساخته
   می‌شود و کاربر به‌عنوان `org_admin` وارد می‌شود.
2. **Import اکسل**: صفحه‌ی «⚙ تنظیمات و Import» → بارگذاری فایل `.xlsx` شرکت. مواد،
   محصولات، BOM، MPS، موجودی، سفارشات باز، پارامترها، سیگنال تقاضا و موجودی کالای
   ساخته‌شده به‌طور خودکار وارد می‌شوند (نگاشت ستون‌ها در `services/import_mapping.py`
   قابل تنظیم برای شرکت‌های با ساختار متفاوت است).
3. **اجرای موتور MRP**: داشبورد → «اجرای موتور MRP». این یک زنجیره کامل را اجرا می‌کند:

   ```
   طبقه‌بندی ABC/XYZ
       → Netting ماهانه غلتان (BOM Explosion + Safety Stock + EOQ)
       → Pegging (ردیابی منشا تقاضا)
       → رهاسازی سفارش خرید
       → توصیه Reschedule سفارشات باز
       → قابلیت تولید (Producible Quantity - گلوگاه)
       → خلاصه محدودیت تولید
       → داشبورد سلامت موجودی (ROP, Order-up-to, پوشش روز)
       → برنامه تولید روزانه (افق ۳۲ روزه)
       → پوشش روزانه کالاهای بحرانی (روز افت زیر SS / روز Stockout)
   ```

4. **مشاهده و اقدام**: اکشن روزانه، سلامت موجودی، قابلیت تولید، Pegging (در جزئیات هر
   ماده)، رهاسازی سفارش خرید (با تأیید)، Reschedule.

## معماری Multi-tenant

- هر داده‌ای (`Material`, `Product`, `BomLine`, ...) از طریق `TenantMixin` یک
  `organization_id` اجباری دارد.
- `app/core/tenancy.py`: `get_current_org_id` در همه‌ی endpoint های داده‌ای اجباری است؛
  هیچ query ای نباید بدون فیلتر `organization_id` نوشته شود.
- نقش‌ها: `super_admin` (پشتیبانی پلتفرم)، `org_admin`، `planner`، `viewer`.
- شرکت‌های جدید صرفاً با «ثبت‌نام سازمان» و Import فایل اکسل خودشان (با نگاشت ستون
  قابل‌تنظیم) بدون هیچ تغییر کدی وارد سیستم می‌شوند.

## افق‌های زمانی دوگانه

| افق | مدل | کاربرد |
|---|---|---|
| ۳۶ ماهه (شمسی، از پارامترها) | `PlanningHorizon` | Netting ماهانه غلتان، MRP اصلی |
| ۳۲ روزه (از امروز) | `DailyPeriod` | برنامه تولید روزانه، پوشش بحرانی روزانه |

## نکات کشف‌شده حین بازسازی (مهم برای نگهداری آینده)

فایل اکسل اصلی چند شیت "داشبورد" فرمول‌محور دارد که در ذخیره‌سازی نهایی **مقدار
cache‌شده ندارند** (کاملاً خالی‌اند): `کالاها_مواد`، `وضعیت_موجودی`، `اکشن_روزانه`،
`انحراف_مصرف_برنامه‌ای`. این برنامه به‌جای import کردن این شیت‌های خالی، مقادیرشان را
مستقیماً از داده‌ی خام (مستر_دیتا_مواد، ورود_موجودی، BOM، MPS) **محاسبه می‌کند** - که
باعث می‌شود این اعداد همیشه به‌روز و صحیح باشند.

ستون «موجودی خالص در دسترس» در شیت `ورود_موجودی` نیز فرمولی و خالی است؛ به‌جایش از
«موجودی کل فیزیکی» منهای «مسدود» و «بازرسی کیفیت» محاسبه می‌شود.

## پوشش کامل ۳۱ شیت فایل اکسل اصلی

| # | شیت اکسل | معادل در برنامه |
|---|---|---|
| 1 | مستر_دیتا_مواد | `Material` |
| 2 | کالاها_مواد | تکمیل `Material` (Z-Score, EOQ - در صورت وجود داده) |
| 3 | BOM_ریز | `BomLine` |
| 4 | MPS_ماهانه | `MpsEntry` |
| 5 | MPS_نیمه‌ساخته | `MpsEntry(is_semi_finished=1)` |
| 6 | ورود_موجودی | `InventoryIntake` |
| 7 | سفارشات_راه | `IncomingOrder` |
| 8 | پارامترها | `Parameter`, `ServiceLevelClassMap`, برچسب واقعی `PlanningHorizon` |
| 9 | MRP_ماهانه | `MrpResult` (موتور `mrp_engine.py`) |
| 10 | Exception_پیام‌های_استثنا | `ExceptionMessage` |
| 11 | طبقه‌بندی_ABC_XYZ | `AbcXyzClassification` |
| 12 | Pegging_ردیابی_تقاضا | `PeggingRecord` |
| 13 | رهاسازی_سفارش_خرید | `PurchaseOrderRelease` |
| 14 | Reschedule_توصیه_سفارشات_باز | `RescheduleRecommendation` |
| 15 | میزان_قابل‌تولید | `ProducibleQuantity` |
| 16 | خلاصه_محدودیت_تولید | `ProductionConstraintSummary` |
| 17 | وضعیت_موجودی | `InventoryStatusSnapshot` (محاسبه‌شده) |
| 18 | اکشن_روزانه | فیلتر روی `InventoryStatusSnapshot` |
| 19 | میانگین 7 روز | `DemandSignal` |
| 20 | موجودی | `FinishedGoodsInventory` |
| 21 | انحراف_مصرف_برنامه‌ای | `ActualConsumption` + سرویس `consumption_deviation.py` |
| 22 | نقشه_برنامه_روزانه | `DailyProductionPlan` (نگاشت به‌صورت رابطه‌ای، نیازی به جدول جدا نیست) |
| 23 | تحلیل_تولید_روزانه | `DailyProductionPlan` + سرویس `daily_production.py` |
| 24 | پوشش_روزانه_بحرانی | `DailyCriticalCoverage` |
| 25-31 | فهرست_تغییرات، خانه، داشبورد، راهنما، دستورالعمل_اجرایی، Sheet1 | مستندات/ناوبری داخلی اکسل - معادل کد ندارند |

## پوشش پرامت Enterprise MRP (بخش‌های ۰ تا ۷)

علاوه بر پوشش کامل ۳۱ شیت اکسل، این سیستم بخش‌های زیر را از پرامت طراحی Enterprise
(بنچمارک Nestlé/Coca-Cola) پیاده‌سازی می‌کند:

| بخش پرامت | پیاده‌سازی | مسیر |
|---|---|---|
| نقش‌ها (بخش ۱) | `mrp_controller`, `production_planner`, `inventory_controller` + RBAC واقعی | `models/organization.py` |
| Lot Sizing ۵ روش (بخش ۲.۳) | L4L, FOQ, EOQ, POQ, Min-Max - انتخابی در سطح هر ماده | `services/mrp_engine.py::apply_lot_sizing` |
| Low-Level Code (بخش ۲.۵) | الگوریتم BFS روی گراف BOM | `services/low_level_code.py` |
| Action Messages (بخش ۲.۷) | new_order/reschedule_in/out/expedite/cancel روی هر نتیجه MRP | `MrpResult.action_code` |
| Work Center / Routing / Work Order (بخش ۳.۱، ۳.۴) | مدل کامل + گردش‌کار MPS→WO | `models/production_execution.py` |
| CRP (بخش ۳.۴) | محاسبه بار/ظرفیت هر خط تولید | `services/crp.py` |
| Sales Orders / Demand Forecast (بخش ۳.۲) | Independent Demand + دقت پیش‌بینی (MAPE) | `models/demand.py` |
| Purchase Requisition → PO + OTIF (بخش ۳.۵) | گردش‌کار کامل با محاسبه خودکار OTIF | `api/routes/execution.py` |
| Batch/Lot Traceability (بخش ۳.۵) | ردیابی رو-به-جلو/رو-به-عقب برای Recall Management | `models/traceability.py` |
| Cycle Count (بخش ۳.۵) | تناوب بر اساس ABC (A ماهانه/B فصلی/C سالانه) | `services/cycle_count_service.py` |
| Audit Trail (بخش ۶) | ثبت خودکار روی هر عملیات حساس | `models/audit.py` |
| What-if Simulation (بخش ۶) | اجرای MRP روی سناریوی فرضی بدون commit | `services/whatif_simulation.py` |
| KPI Dashboard کامل (بخش ۵) | Inventory Turnover, DOS, MAPE, Schedule Adherence, Utilization, Fill Rate, Slow-moving, Exception Aging, ABC/XYZ Matrix, OTIF | `services/kpi_dashboard.py` |
| ۳ View نقش‌محور (بخش ۵) | `/api/dashboard/my-view` بر اساس نقش کاربر پاسخ متفاوت می‌دهد | `api/routes/enterprise.py` |

### وضعیت نهایی گپ‌های قبلی (همه بسته شدند)
- ✅ **Drag & Drop واقعی**: تخته زمان‌بندی تولید حالا HTML5 Drag & Drop واقعی دارد (کشیدن کارت با ماوس، نه دکمه).
- ✅ **Webhook اعلان واقعی**: هر سازمان می‌تواند در تنظیمات یک Webhook URL (سازگار با Slack/Teams) وارد کند؛ بعد از هر اجرای MRP، هشدارهای بحرانی خودکار ارسال می‌شوند. با یک سرور محلی واقعی تست و تأیید شد (تحویل موفق پیام).
- ✅ **Multi-Warehouse**: با تصمیم معماری آگاهانه (نه صرفاً افزودن فیلد) - موتور MRP در سطح سازمان نت می‌کند (جلوگیری از Double-Counting) و یک سرویس مجزای Warehouse Balancing موجودی نامتوازن بین انبارها را شناسایی و انتقال پیشنهاد می‌دهد (الگوی SAP APO/Oracle Fusion). با داده واقعی نامتوازن (۱۰۰۰ در یک انبار، صفر در دیگری) تست شد و پیشنهاد انتقال صحیح (۵۰۰ واحد) تولید کرد.

### محدودیت‌های باقی‌مانده (صادقانه، آخرین لیست)
- `inventory_turnover` یک تقریب است (COGS از BOM-exploded gross requirement ۱۲ ماه اول، نه هزینه واقعی حسابداری).
- Warehouse Balancing فرض توزیع مساوی هدف می‌کند (نه بر اساس تقاضای واقعی هر سایت) - قابل بهبود با اتصال به Demand Forecast در سطح انبار.
- What-if Simulation سبک است (فقط ۴ دوره، فقط مواد تحت تأثیر مستقیم).


- تست واقعی مرورگر (E2E) انجام نشده؛ فقط `npm run build` و تست API/سرور تأیید شده است.
- تقویم شمسی به‌صورت کامل پیاده‌سازی نشده؛ `PlanningHorizon.period_start/end` تقریبی
  میلادی است ولی `period_label` برچسب واقعی شمسی از فایل اکسل را نشان می‌دهد.
- Alembic برای migration آماده نیست؛ در حال حاضر از `Base.metadata.create_all` در startup
  استفاده می‌شود (مناسب توسعه؛ برای پروداکشن واقعی نیاز به migration رسمی دارد).
