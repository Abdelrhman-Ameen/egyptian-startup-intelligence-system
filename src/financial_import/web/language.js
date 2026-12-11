(() => {
  "use strict";
  const key = "esis.language.v1";
  const pairs = [
    ["لوحة التحكم الذكية","Smart dashboard"],
    ["نظرة موحدة على مخاطر التعثر (LightGBM + SHAP)، التدفق النقدي، استمرارية السيولة، والسياق الاقتصادي المصري.","A unified view of financial distress risk (LightGBM + SHAP), cash flow, runway, and Egypt's economic context."],
    ["جرب سيناريو What-If","Try a what-if scenario"],["اسأل FinChat عن شركتك","Ask FinChat about your company"],
    ["ابدأ بتحميل بيانات شركتك أو جرّب شركة جاهزة","Upload your company data or explore a sample company"],
    ["ارفع ملف Excel/CSV مالي أو اختر إحدى الشركات التجريبية لعرض توقع المخاطر بالذكاء الاصطناعي وتفسير SHAP وخطة الكاش.","Upload a financial Excel/CSV file or choose a sample company to explore AI risk predictions, SHAP explanations, and cash planning."],
    ["تحميل Company A (stable)","Load Company A (stable)"],["أدخل أرقام يدوية","Enter figures manually"],
    ["احتمال التعثر المالي (LightGBM)","Financial distress probability (LightGBM)"],["غير محسوب","Not calculated"],["عتبة التنبيه: 46%","Alert threshold: 46%"],
    ["استمرارية السيولة (Runway Survival)","Liquidity runway"],["أفق الكاش المتاح وتغطية حد الأمان","Available cash runway and safety-floor coverage"],
    ["مؤشر صحة النمو (Growth Health)","Growth health"],["الهوامش والعائد وتطور التحصيل","Margins, returns, and collection trends"],
    ["رصيد الكاش النهائي المتوقع","Projected ending cash"],["صافي التدفقات خلال الخطة","Net cash flow over the plan"],
    ["منحنى التدفق النقدي الشهري","Monthly cash flow"],["رصيد نهاية كل شهر مقارنة بحد الأمان النقدي","Month-end cash compared with the cash safety floor"],
    ["حمّل ملف تدفقات نقدية أو شركة تجريبية لعرض الرسم البياني.","Load a cash-flow file or sample company to view this chart."],
    ["تفسير الذكاء الاصطناعي (SHAP Drivers)","AI explanation (SHAP drivers)"],
    ["أكثر النسب المالية تأثيرًا في رفع أو خفض احتمال التعثر","Financial ratios with the greatest impact on distress risk"],
    ["بمجرد توافر القوائم المالية تظهر هنا عوامل SHAP بالتفصيل.","SHAP drivers will appear here once financial statements are available."],
    ["المؤشرات والنسب المالية الرئيسية","Key financial metrics and ratios"],
    ["نسب بولندا الـ 13 ومؤشرات السيولة والربحية المحسوبة من القوائم","The 13 Poland ratios and liquidity and profitability metrics calculated from your statements"],
    ["لا توجد قوائم مالية محملة بعد.","No financial statements have been loaded yet."],["ملخص السياق الاقتصادي المصري","Egypt economic context"],
    ["أحدث المؤشرات المنشورة من قاعدة المعرفة المحلية","Latest indicators in the local knowledge base"],["استعراض الكل ←","View all ←"],
    ["المساعد الذكي FinChat","FinChat assistant"],["اسأل عن السوق المصري، اطلب تحليل مخاطر شركتك بـ SHAP، أو جرب سيناريوهات الكاش.","Ask about the Egyptian market, request a SHAP risk analysis, or explore cash-flow scenarios."],
    ["محادثة جديدة","New chat"],["المصادر","Sources"],["إيه القرار اللي بتدرسه؟","What decision are you evaluating?"],
    ["اسأل عن السوق المصري أو اطلب تحليل مخاطر شركتك وربطه بالواقع الاقتصادي. المراجع تظهر بوضوح جنب الرد.","Ask about the Egyptian market or analyze company risk in its economic context. References appear alongside each answer."],
    ["توسّع","Expansion"],["أدرس إيه قبل ما أفتح فرع جديد؟","What should I consider before opening a new branch?"],
    ["مخاطر + سوق","Risk + market"],["حلل مخاطر شركتي بـ SHAP وقارنها ببيئة السوق في مصر","Analyze my company's risk with SHAP and compare it with Egypt's market conditions"],
    ["اقتصاد","Economy"],["كام كان التضخم السنوي في مصر في 2024؟","What was Egypt's annual inflation rate in 2024?"],
    ["سؤالك","Your message"],["اكتب سؤالك…","Type your question…"],["راجع الملف","Review file"],["إزالة المرفق","Remove attachment"],
    ["إرفاق ملف Excel أو CSV","Attach an Excel or CSV file"],["إرسال","Send"],
    ["تقدر تكتب أرقام افتراضية، أو ترفع ملفك، أو تطلب تحليل مخاطر SHAP.","Enter sample figures, upload your file, or ask for a SHAP risk analysis."],
    ["لسطر جديد","for a new line"],["مصادر الإجابة هتظهر هنا.","Answer sources will appear here."],
    ["اضغط على رقم الاستشهاد في الرد عشان تشوف المرجع والجزء المستخدم منه.","Select a citation number in the answer to see its source and supporting excerpt."],
    ["محاكي السيناريوهات (What-If)","Scenario simulator (what-if)"],
    ["ركّب قرارات متعددة (خفض مصاريف، تعيين، تغير دولار، فائدة، جدولة فاتورة) وشوف الأثر الفوري على الكاش والتمويل ومخاطر التعثر.","Combine decisions—cost cuts, hiring, exchange-rate or interest changes, and invoice rescheduling—and see their impact on cash, funding needs, and distress risk."],
    ["مسح كل القرارات","Clear all decisions"],["تشغيل المحاكاة","Run simulation"],["إضافة قرار للسيناريو","Add a decision"],
    ["نوع القرار","Decision type"],["تعديل بند كاش (تسويق/رواتب/مبيعات/إيجار)","Adjust a cash-flow item (marketing, payroll, sales, or rent)"],
    ["تعيين موظف جديد","Hire an employee"],["تغير سعر الصرف (USD/EGP)","Change the exchange rate (USD/EGP)"],
    ["تغير سعر الفائدة (نقاط مئوية)","Change the interest rate (percentage points)"],["تغير أسعار الموردين (%)","Change supplier prices (%)"],
    ["إعادة جدولة فاتورة","Reschedule an invoice"],["بداية التطبيق (الشهر)","Start month"],["البند النقدي","Cash-flow item"],
    ["التسويق (Marketing)","Marketing"],["الرواتب (Payroll)","Payroll"],["تحصيل العملاء المحلي","Local customer collections"],
    ["الإيجار والمرافق","Rent and utilities"],["مدفوعات الموردين","Supplier payments"],["مصاريف تشغيل أخرى","Other operating expenses"],
    ["إنفاق رأسمالي (CapEx)","Capital expenditure (CapEx)"],["ضخ رأسمال / استثمار","Capital injection / investment"],
    ["طريقة التعديل","Adjustment method"],["نسبة مئوية (%)","Percentage (%)"],["مبلغ ثابت (ج.م)","Fixed amount (EGP)"],
    ["القيمة (سالب للخفض، موجب للزيادة)","Amount (negative to reduce, positive to increase)"],
    ["تطبيق شهري متكرر من شهر البداية","Repeat monthly from the start month"],["تأثير الدولار على","Apply exchange-rate change to"],
    ["التحصيل والمدفوعات معًا","Collections and payments"],["المدفوعات فقط","Payments only"],["التحصيلات فقط","Collections only"],
    ["تكلفة تجهيزات لمرة واحدة (ج.م)","One-time equipment cost (EGP)"],["اختر الفاتورة","Select an invoice"],["شهر السداد الجديد","New payment month"],
    ["＋ أضف للسيناريو","＋ Add to scenario"],["تطبيق التمويل المقترح تلقائيًا","Apply the suggested funding automatically"],    ["لم تضف قرارات بعد. أضف قرارًا أو اختر سيناريو سريع:","No decisions yet. Add one or choose a quick scenario:"],
    ["خفض التسويق 20%","Reduce marketing by 20%"],["ارتفاع الدولار 15%","Increase the USD exchange rate by 15%"],
    ["تعيين موظف (15 ألف)","Hire an employee (EGP 15,000)"],["الكاش النهائي (الأساس ← السيناريو)","Ending cash (baseline → scenario)"],
    ["التمويل المطلوب لتفادي العجز","Funding needed to avoid a shortfall"],["أثر السيناريو على Distress risk (ML)","Scenario impact on distress risk (ML)"],
    ["يتطلب قوائم مالية مع جدول الكاش","Financial statements and a cash-flow schedule are required"],
    ["مقارنة مسار الكاش: الأساس مقابل السيناريو","Cash-flow comparison: baseline vs. scenario"],
    ["الخط المتقطع = الخطة الأصلية · الخط المتصل = بعد القرارات","Dashed line = baseline plan · solid line = after decisions"],
    ["حمّل ملف تدفق نقدي واضغط «تشغيل المحاكاة».","Load a cash-flow file, then select “Run simulation”."],
    ["جدول المقارنة الشهرية","Monthly comparison"],["لا توجد بيانات محاكاة بعد.","No simulation data yet."],
    ["استيراد ومراجعة القوائم المالية","Import and review financial statements"],
    ["تحليل ملفات Excel/CSV ذاتيًا، ربط البنود عربي/إنجليزي، ومزامنة البيانات مباشرة مع الداشبورد وFinChat.","Analyze Excel/CSV files, map Arabic and English line items, and sync data with the dashboard and FinChat."],
    ["تحميل قالب CSV","Download CSV template"],["بروفايل الشركة وإدخال البيانات السريع","Company profile and quick data entry"],
    ["حدّد بيانات مشروعك، أو أدخل أرقامك المالية الأساسية مباشرة لتشغيل موديل LightGBM وSHAP فورًا بدون ملف Excel.","Set up your company profile or enter key figures to run LightGBM and SHAP without an Excel file."],
    ["بيانات الشركة الناشئة","Startup profile"],["اسم الشركة","Company name"],["شركتي الناشئة","My startup"],
    ["القطاع","Sector"],["تجزئة ومطاعم / أغذية","Retail, restaurants, and food"],["تكنولوجيا مالية (FinTech)","Financial technology (FinTech)"],
    ["تجارة إلكترونية","E-commerce"],["برمجيات / SaaS","Software / SaaS"],["صناعة وتوريد","Manufacturing and supply"],["خدمات","Services"],
    ["المرحلة","Stage"],["فكرة / قبل الإطلاق","Idea / pre-launch"],["إيرادات مبكرة","Early revenue"],["نمو وتوسع","Growth and expansion"],
    ["عدد الفريق","Team size"],["سنة التأسيس","Founding year"],["التعرض للعملة الأجنبية (USD)","Foreign-currency exposure (USD)"],
    ["منخفض","Low"],["متوسط","Medium"],["مرتفع (استيراد / تكاليف دولارية)","High (imports / USD costs)"],
    ["حد الأمان للكاش (اختياري - ج.م)","Cash safety floor (optional, EGP)"],["مثلاً 50000","For example: 50000"],
    ["ملاحظات استراتيجية","Strategic notes"],["مثلاً: خطة فتح فرع جديد أو الاعتماد على موردين محليين…","For example: plans to open a branch or rely on local suppliers…"],
    ["حفظ البروفايل وتحديث اللوحة","Save profile and refresh dashboard"],
    ["إدخال أرقام مالية سريعة (بديل مؤقت لملف Excel)","Quick financial entry (temporary alternative to Excel)"],
    ["تُستخدم عند عدم وجود قائمة مالية مرفوعة لحساب نسب بولندا ومؤشر خطر التعثر فورًا.","Used when no financial statement is uploaded to calculate Poland ratios and distress risk."],
    ["المبيعات / الإيرادات","Sales / revenue"],["صافي الربح (أو الخسارة بالسالب)","Net profit (or loss as a negative value)"],
    ["مجمل الربح","Gross profit"],["الربح التشغيلي (EBIT)","Operating profit (EBIT)"],["إجمالي الأصول","Total assets"],
    ["الأصول المتداولة","Current assets"],["إجمالي الالتزامات","Total liabilities"],["الالتزامات قصيرة الأجل","Current liabilities"],
    ["حقوق الملكية","Equity"],["النقدية وما في حكمها","Cash and cash equivalents"],["المخزون","Inventory"],
    ["الذمم المدينة (العملاء)","Accounts receivable"],["إجمالي التكاليف","Total costs"],["مصروف الفائدة","Interest expense"],
    ["احسب المخاطر وSHAP الآن","Calculate risk and SHAP"],["تفريغ","Clear"],["حالة المحركات وقاعدة المعرفة","Model and knowledge-base status"],
    ["جارٍ التحميل…","Loading…"],["راجع بنود القوائم المالية والفترات","Review statement line items and periods"],
    ["إغلاق المراجعة","Close review"],["إغلاق المصادر","Close sources"],["أسئلة ممكن تبدأ بيها","Suggested questions"],
    ["السيناريو المعدل","Adjusted scenario"],["الخطة الأصلية","Original plan"],["رصيد نهاية الشهر","Month-end balance"],
    ["حد الأمان","Safety floor"],["مغطى","Covered"],["عجز متوقع","Expected shortfall"],
    ["أبحث عن مصادر في قاعدة المعرفة…","Searching the knowledge base…"],["أبحث عن مصادر للسؤال على الإنترنت…","Searching the web for sources…"],
    ["جاهز للمحاكاة · ","Ready for simulation · "],["الصيغ المدعومة: Excel ‎.xlsx‎ وCSV ‎.csv‎.","Supported formats: Excel ‎.xlsx‎ and CSV ‎.csv‎."],
    ["جارٍ قراءة الملف…","Reading file…"],["تعذرت قراءة الملف.","The file could not be read."],
    ["بانتظار مراجعة البنود · ","Waiting for item review · "],["انقطع الاتصال بالخادم. حاول مرة أخرى.","The server connection was interrupted. Please try again."],
    ["مراجع مرتبطة","Related references"],["افتح المصدر","Open source"],["ترخيص المصدر","Source license"],
    ["تحليل المخاطر ML + SHAP","ML risk analysis + SHAP"],["دمج ML + SHAP + بحث السوق (RAG)","ML + SHAP + market research (RAG)"],
    ["محاكاة التدفقات النقدية","Cash-flow simulation"],["دمج المحاكاة + بحث السوق (RAG)","Simulation + market research (RAG)"],
    ["النسب والمؤشرات المالية","Financial ratios and metrics"],["قراءة القوائم المالية","Financial statement analysis"],
    ["بحث قاعدة المعرفة (RAG)","Knowledge-base search (RAG)"],["مؤشر اقتصادي مؤرخ","Historical economic indicator"],
    ["بحث ويب موثق","Cited web search"],["تعذر إكمال الطلب.","The request could not be completed."],
    ["لم يكتمل الرد. حاول مرة أخرى.","The response was incomplete. Please try again."],["جارٍ تجهيز الرد…","Preparing your answer…"],
    ["يعمل محليًا","Running locally"],["الموديل المحلي غير متاح","Local model unavailable"],["Gemini · جاهز","Gemini · ready"],
    ["يحتاج Gemini إلى إعداد المفتاح","Gemini API key needs setup"],["تعذر الاتصال بالخادم","Could not connect to the server"],
    ["تعذر تحميل العينة.","Could not load the sample."],["تعذر قراءة الملف.","Could not read the file."],
    ["ارفع القوائم المالية لحساب المخاطر","Upload financial statements to calculate risk"],
    ["يتطلب جدول كاش أو نسبة التداول","A cash-flow schedule or current ratio is required"],
    ["مؤشر الأداء التشغيلي","Operating performance indicator"],["يتطلب بيانات مبيعات وأرباح","Sales and profit data are required"],
    ["مزود الـ LLM","LLM provider"],["حالة المولّد","Generation status"],["جاهز للرد","Ready to respond"],
    ["يحتاج مفتاح API / Ollama","API key or Ollama is required"],["سجلات قاعدة المعرفة","Knowledge-base records"],
    ["المصادر المفهرسة","Indexed sources"],["الكتب المرجعية","Reference books"],["القراءات السنوية (WDI)","Annual observations (WDI)"],
    ["بحث الويب","Web search"],["موديل التوقع المالي","Financial prediction model"],    ["FinVision · FinChat","FinVision · FinChat"],["Egyptian Startup Intelligence System","نظام معلومات الشركات الناشئة المصرية"],
    ["No financial file loaded","لا يوجد ملف مالي محمّل"],["Upload Excel / CSV","رفع Excel / CSV"],["Load a sample company…","تحميل شركة تجريبية"],
    ["Company A (stable)","Company A (مستقرة)"],["Company B (cash pressure)","Company B (ضغط نقدي)"],["Company C (moderate risk)","Company C (مخاطر متوسطة)"],
    ["Checking system…","جاري فحص النظام…"],["Light","فاتح"],["Dark","داكن"],["Appearance","المظهر"],["Light theme","السمة الفاتحة"],["Dark theme","السمة الداكنة"],
    ["Overview","نظرة عامة"],["FinChat assistant","مساعد FinChat"],["Scenario simulator","محاكي السيناريوهات"],
    ["Financial statements","القوائم المالية"],["Market intelligence","ذكاء السوق"],["Company profile","ملف الشركة"],
    ["Current assessment","التقييم الحالي"],["Distress risk (ML)","مخاطر التعثر (ML)"],["Liquidity stability","استقرار السيولة"],["Business growth","نمو الأعمال"],["Main navigation","التنقل الرئيسي"],
    ["MACRO & MARKET RESEARCH","أبحاث الاقتصاد والسوق"],["Egypt Market Intelligence","ذكاء السوق المصري"],
    ["Explore economic indicators, trusted reports, and open financial references in one searchable library.","استكشف المؤشرات الاقتصادية والتقارير الموثوقة والمراجع المالية المفتوحة في مكتبة قابلة للبحث."],
    ["Curated public sources","مصادر عامة منتقاة"],["Built for Egyptian businesses","مصمم للشركات المصرية"],["EGYPT · INSIGHT","مصر · رؤى"],
    ["Search","بحث"],["Search inflation, interest rates, funding, or an industry…","ابحث في التضخم وأسعار الفائدة والتمويل والقطاعات…"],
    ["Browse sources","تصفح المصادر"],["All sources","كل المصادر"],["Egypt indicators","مؤشرات مصر"],["Books & open references","كتب ومراجع مفتوحة"],
    ["RESEARCH LIBRARY","مكتبة الأبحاث"],["Explore the evidence","استكشف الأدلة"],["Loading sources…","جارٍ تحميل المصادر…"],
    ["Public-source catalogue","فهرس المصادر العامة"],["Economic indicator","مؤشر اقتصادي"],["Reference","مرجع"],["Application","دراسة تطبيقية"],["Open source ↗","فتح المصدر ↗"],
    ["Try again","إعادة المحاولة"],["Unable to refresh sources","تعذر تحديث المصادر"],
    ["No matching sources. Try another search or collection.","لم نعثر على مصادر مطابقة. جرّب بحثًا أو مجموعة أخرى."],
    ["Market intelligence is temporarily unavailable.","ذكاء السوق غير متاح مؤقتًا."],["Check the local API service and try again.","تحقق من خدمة API المحلية وحاول مرة أخرى."],
    ["Financial Statement Standardization","توحيد القوائم المالية"],["ESIS","ESIS"],
    ["Upload one or more workbooks, review the detected line items and periods, then create a standardized dataset with Poland ratios.","ارفع ملفًا أو أكثر، وراجع البنود والفترات المكتشفة، ثم أنشئ مجموعة بيانات موحدة تتضمن نسب بولندا."],
    ["Financial statement files","ملفات القوائم المالية"],
    ["Upload up to 8 XLSX or CSV files, up to 2 MB each. Upload all files for one company together to combine them into a single dataset.","ارفع حتى 8 ملفات XLSX أو CSV، بحد أقصى 2 ميجابايت لكل ملف. ارفع ملفات الشركة معًا لدمجها في مجموعة بيانات واحدة."],
    ["Select files","اختيار الملفات"],["CSV delimiter","فاصل CSV"],["Detect automatically","اكتشاف تلقائي"],["Comma","فاصلة"],["Semicolon","فاصلة منقوطة"],["Tab","علامة جدولة"],["Analyze files","تحليل الملفات"],
    ["Review detected statements and mappings","مراجعة القوائم والربط المكتشف"],["Standardized company name","اسم الشركة الموحد"],
    ["Currency and amount units","العملة ووحدات المبالغ"],["Default currency","العملة الافتراضية"],["Default unit for undetected amounts","الوحدة الافتراضية للمبالغ غير المكتشفة"],
    ["Units","وحدات"],["Thousands","آلاف"],["Millions","ملايين"],["Apply defaults to undetected values","تطبيق القيم الافتراضية على القيم غير المكتشفة"],
    ["Periods with no detected currency or unit are prefilled using the defaults above. Verify these values against the source files before confirming.","تُملأ الفترات التي لم تُكتشف عملتها أو وحدتها بالقيم الافتراضية أعلاه. تحقق من هذه القيم بمقارنتها بالملفات المصدر قبل الاعتماد."],
    ["Detected periods","الفترات المكتشفة"],
    ["Review each statement's start and end dates, basis, currency, and unit multiplier. Amounts are converted to base currency units in the final dataset.","راجع تاريخ البداية والنهاية والأساس والعملة ومعامل الوحدة لكل قائمة. تُحوّل المبالغ إلى وحدات العملة الأساسية في مجموعة البيانات النهائية."],
    ["File and sheet","الملف والورقة"],["Statement type","نوع القائمة"],["Period start","بداية الفترة"],["Period end","نهاية الفترة"],
    ["Basis","الأساس"],["Currency","العملة"],["Unit multiplier","معامل الوحدة"],["Map financial line items","ربط البنود المالية"],
    ["Exact known-name matches may be preselected. Review every selection; model suggestions are never accepted automatically.","قد تُحدد المطابقات الدقيقة للأسماء المعروفة مسبقًا. راجع كل اختيار؛ لن تُعتمد اقتراحات النموذج تلقائيًا."],
    ["I reviewed the line items, periods, currency, and amount units.","راجعت البنود والفترات والعملة ووحدات المبالغ."],
    ["Confirm review and generate DataFrame","اعتماد المراجعة وإنشاء DataFrame"],["Standardized result","النتيجة الموحدة"],["Download CSV","تنزيل CSV"],
    ["Income statement","قائمة الدخل"],["Balance sheet","الميزانية العمومية"],["Cash flow statement","قائمة التدفقات النقدية"],
    ["Periods in rows","الفترات في صفوف"],["Periods in columns","الفترات في أعمدة"],["Long format","تنسيق طولي"],
    ["Source line item","البند في الملف المصدر"],["Values and periods","القيم والفترات"],["Model suggestion","اقتراح النموذج"],["Standardized item","البند الموحد"],
    ["No clear suggestion. Choose an item manually or skip this line.","لا يوجد اقتراح واضح. اختر بندًا يدويًا أو تخط هذا السطر."],
    ["Exact name match","مطابقة اسم دقيقة"],["Text similarity","تشابه نصي"],["Skip item","تخط البند"],
    ["Default value — verify against the source file","قيمة افتراضية — تحقق منها بمقارنتها بالملف المصدر"],
    ["Period basis","أساس الفترة"],["Output unit","وحدة الإخراج"],["Source statements","القوائم المصدر"],["Source unit multipliers","معاملات وحدات المصدر"],
    ["Missing ratios and inputs","النسب والمدخلات الناقصة"],["Warnings","تحذيرات"],["Company","الشركة"],["Missing: ","ناقص: "],
    ["Zero denominator: ","مقام يساوي صفرًا: "],["Periods do not align","الفترات غير متطابقة"],["actual / forecast / opening","فعلي / متوقع / افتتاحي"],["Select a unit","اختر الوحدة"],
    ["No matching sources. Try another search or collection.","لم نعثر على مصادر مطابقة. جرّب بحثًا أو مجموعة أخرى."],
    ["Could not load the sample.","تعذر تحميل العينة."],["Could not read the file.","تعذرت قراءة الملف."],
    ["Upload financial statements to calculate risk","ارفع القوائم المالية لحساب المخاطر"],
    ["A cash-flow schedule or current ratio is required","يتطلب جدول كاش أو نسبة التداول"],["Operating performance indicator","مؤشر الأداء التشغيلي"],
    ["Sales and profit data are required","يتطلب بيانات مبيعات وأرباح"],["The request failed. Please try again.","تعذر تنفيذ الطلب. حاول مرة أخرى."],
    ["Searching the knowledge base…","أبحث عن مصادر في قاعدة المعرفة…"],["Searching the web for sources…","أبحث عن مصادر للسؤال على الإنترنت…"],
    ["Ready for simulation · ","جاهز للمحاكاة · "],["Supported formats: Excel ‎.xlsx‎ and CSV ‎.csv‎.","الصيغ المدعومة: Excel ‎.xlsx‎ وCSV ‎.csv‎."],
    ["Reading file…","جارٍ قراءة الملف…"],["The file could not be read.","تعذرت قراءة الملف."],["Waiting for item review · ","بانتظار مراجعة البنود · "],
    ["The server connection was interrupted. Please try again.","انقطع الاتصال بالخادم. حاول مرة أخرى."],["Related references","مراجع مرتبطة"],
    ["Open source","افتح المصدر"],["Source license","ترخيص المصدر"],["ML risk analysis + SHAP","تحليل المخاطر ML + SHAP"],
    ["ML + SHAP + market research (RAG)","دمج ML + SHAP + بحث السوق (RAG)"],["Cash-flow simulation","محاكاة التدفقات النقدية"],
    ["Simulation + market research (RAG)","دمج المحاكاة + بحث السوق (RAG)"],["Financial ratios and metrics","النسب والمؤشرات المالية"],
    ["Financial statement analysis","قراءة القوائم المالية"],["Knowledge-base search (RAG)","بحث قاعدة المعرفة (RAG)"],
    ["Historical economic indicator","مؤشر اقتصادي مؤرخ"],["Cited web search","بحث ويب موثق"],["The request could not be completed.","تعذر إكمال الطلب."],
    ["The response was incomplete. Please try again.","لم يكتمل الرد. حاول مرة أخرى."],["Preparing your answer…","جارٍ تجهيز الرد…"],
    ["Running locally","يعمل محليًا"],["Local model unavailable","الموديل المحلي غير متاح"],["Gemini · ready","Gemini · جاهز"],
    ["Gemini API key needs setup","يحتاج Gemini إلى إعداد المفتاح"],["Could not connect to the server","تعذر الاتصال بالخادم"],
    ["LLM provider","مزود الـ LLM"],["Generation status","حالة المولّد"],["Ready to respond","جاهز للرد"],
    ["API key or Ollama is required","يحتاج مفتاح API / Ollama"],["Knowledge-base records","سجلات قاعدة المعرفة"],
    ["Indexed sources","المصادر المفهرسة"],["Reference books","الكتب المرجعية"],["Annual observations (WDI)","القراءات السنوية (WDI)"],
    ["Web search","بحث الويب"],["Financial prediction model","موديل التوقع المالي"],
    ["Switch language","تبديل اللغة"],["Switch to Arabic","التبديل إلى العربية"],["Switch to English","التبديل إلى الإنجليزية"],
    ["Could not load the sample.","تعذر تحميل العينة."],["Could not read the file.","تعذرت قراءة الملف."],
    ["Net profit","صافي الربح"],["Sales","المبيعات / الإيرادات"],["Total sales","إجمالي المبيعات"],["Total assets","إجمالي الأصول"],
    ["Total liabilities","إجمالي الالتزامات"],["Current assets","الأصول المتداولة"],["Current liabilities","الالتزامات قصيرة الأجل"],
    ["EBIT","الربح التشغيلي (EBIT)"],["Equity","حقوق الملكية"],["Inventory","المخزون"],["Receivables","الذمم المدينة"],
    ["Total costs","إجمالي التكاليف"],["Cash and cash equivalents","النقدية وما في حكمها"],["Cost of sales","تكلفة المبيعات"],
    ["Gross profit","مجمل الربح"],["Interest expense","مصروف الفائدة"],
    ["Period start for ","بداية الفترة لـ "],["Period end for ","نهاية الفترة لـ "],["Period basis for ","أساس الفترة لـ "],
    ["Period currency for ","عملة الفترة لـ "],["Unit multiplier for ","معامل الوحدة لـ "],["Map ","اربط "],["View source ","عرض المصدر "],
  ];
  pairs.push(
    ["القائمة","Menu"],["مجموعة المصادر","Source collection"],["مراجعة بيانات الفترات","Review period metadata"],
    ["DataFrame القوائم المالية الموحدة","Standardized financial statement DataFrame"],
    ["استيراد القوائم المالية","Import financial statements"],["مراجعة بنود القوائم المالية","Review financial statement items"],
    ["بحث التضخم وأسعار الفائدة والتمويل والقطاعات…","Search inflation, interest rates, funding, or an industry…"],
    ["تبديل اللغة إلى العربية","Switch language to Arabic"],["التبديل إلى الإنجليزية","Switch language to English"],
    ["احذف القرار","Remove decision"],["الشهر","Month"],["تحصيل الأساس","Baseline collections"],
    ["مدفوعات الأساس","Baseline payments"],["إغلاق الأساس","Baseline closing cash"],
    ["إغلاق السيناريو","Scenario closing cash"],["الفرق","Difference"],
    ["النسبة (% سالب للخفض، موجب للزيادة)","Percent (negative to reduce, positive to increase)"],
    ["المبلغ (ج.م سالب للخفض، موجب للزيادة)","Amount (EGP, negative to reduce, positive to increase)"],
    ["الراتب الشهري (ج.م)","Monthly salary (EGP)"],["تغير نسبي (%)","Relative change (%)"],
    ["سعر دولار جديد (ج.م)","New USD rate (EGP)"],["نسبة تغير الدولار (%)","USD rate change (%)"],
    ["سعر الصرف الجديد (ج.م/دولار)","New exchange rate (EGP/USD)"],
    ["تغير الفائدة (نقاط مئوية، مثلاً 2 أو -2)","Interest-rate change (percentage points, e.g. 2 or -2)"],
    ["تعذر تشغيل المحاكاة.","Could not run the simulation."],["حمّل شركة تجريبية أو ملف كاش أولاً.","Load a sample company or cash-flow file first."],
    ["مستقر","Stable"],["تحت المراقبة","Under watch"],["ضغط سيولة","Liquidity pressure"],["غير متاح","Unavailable"],
    ["نمو قوي","Strong growth"],["نمو متوازن","Balanced growth"],["نمو محدود","Limited growth"],
    ["Exact name match","مطابقة اسم دقيقة"],["Text similarity","تشابه نصي"],["Skip item","تخط البند"],
    ["Formula value unavailable","القيمة الحسابية غير متاحة"],
    ["Complete the period end date, basis, currency, and unit multiplier for every entry.","أكمل تاريخ نهاية الفترة والأساس والعملة ومعامل الوحدة لكل سجل."],
    ["actual / forecast / opening","فعلي / متوقع / افتتاحي"],["Select a unit","اختر الوحدة"],
    ["Default value — verify against the source file","قيمة افتراضية — تحقق منها بمقارنتها بالملف المصدر"],
    ["Analysis complete. Review periods and mappings, then confirm the result.","اكتمل التحليل. راجع الفترات والربط ثم اعتمد النتيجة."],
    ["Undetected currency and unit values were updated from the defaults. Verify them before confirming.","تم تحديث العملات والوحدات غير المكتشفة بالقيم الافتراضية. تحقق منها قبل الاعتماد."],
    ["Standardization is complete. Available ratios have been calculated.","اكتمل التوحيد وحُسبت النسب المتاحة."],
    ["Review the data and check the confirmation box before generating the dataset.","راجع البيانات وحدد مربع التأكيد قبل إنشاء مجموعة البيانات."],
    ["Enter a company name before standardizing the data.","أدخل اسم الشركة قبل توحيد البيانات."],
    ["The request failed. Please try again.","تعذر تنفيذ الطلب. حاول مرة أخرى."]
  );
  pairs.push(
    ["استغرق الطلب وقتًا طويلًا. تحقق من تشغيل خدمة API المحلية ثم أعد المحاولة.","The request took too long. Check that the local API service is running, then retry."],
    ["تعذر الوصول إلى API المحلي. شغّل خادم التطبيق ثم أعد المحاولة.","The local API could not be reached. Start the application server and retry."]
  );
  const maps={ar:new Map(),en:new Map()};
  const add=(ar,en)=>{const p={ar:String(ar),en:String(en)};for(const locale of ["ar","en"]){maps[locale].set(p.ar,p);maps[locale].set(p.en,p);}return p;};
  pairs.push(
    ["FinVision · FinChat | ESIS","FinVision · FinChat | ESIS"],["مجموعة المصادر","Source collection"],
    ["تحميل شركة تجريبية","Load sample company"],["العربية","العربية"],
    ["ماكرو وأبحاث السوق","MACRO & MARKET RESEARCH"],["مصر · رؤى","EGYPT · INSIGHT"],
    ["بحث التضخم وأسعار الفائدة والتمويل والقطاعات…","Search inflation, interest rates, funding, or an industry…"],
    ["مصادر مطابقة","No matching sources"],["مصدر","source"],["مصادر","sources"],["عرض ","Showing "],
    ["مصدر غير معنون","Untitled source"],["دراسة تطبيقية: ","Application: "],
    ["أعاد الخادم حالة ","The server returned status "],["لم تتضمن استجابة API قائمة مصادر.","The API response did not include a source list."],
    ["إدخال يدوي","Manual input"],["استخدم البيانات التي تمت مراجعتها في FinChat","Use reviewed data in FinChat"],
    ["رخصة المصدر","Source license"],["مراجعة بيانات الفترات","Review period metadata"],
    ["DataFrame القوائم المالية الموحدة","Standardized financial statement DataFrame"],
    ["يجب إكمال بيانات المراجعة قبل إنشاء DataFrame.","Review data is incomplete."],
    ["أول شهر ينزل فيه الرصيد تحت حد الأمان: ","First month cash falls below the safety floor: "],
    ["الرصيد النقدي يغطي كامل أفق التوقع (","Cash covers the full forecast horizon ("],
    [" دون كسر حد الأمان."," months) without falling below the safety floor."],
    ["التمويل المطلوب لتغطية العجز: ","Funding needed to cover the shortfall: EGP "],
    ["تقدير مبدئي مبني على نسبة التداول (","Preliminary estimate based on a current ratio of "],
    [") لعدم وجود جدول كاش شهري.","x; no monthly cash-flow schedule is available."],
    ["هامش صافي الربح: ","Net profit margin: "],["تغير التحصيل النقدي خلال الخطة: ","Change in cash collections over the plan: "],
    ["تنبيه البروفايل: تعرض مرتفع للعملة الأجنبية يتطلب اختبار حساسية الدولار.","Profile note: high foreign-currency exposure calls for USD sensitivity analysis."],
    ["دوران الأصول (المبيعات ÷ الأصول)","Asset turnover (sales ÷ assets)"],
    ["إجمالي الالتزامات ÷ الأصول","Total liabilities ÷ assets"],["رأس المال العامل ÷ الأصول","Working capital ÷ assets"],
    ["نسبة التداول (Current Ratio)","Current ratio"],["العائد على الأصول (ROA)","Return on assets (ROA)"],
    ["EBIT ÷ الأصول","EBIT ÷ assets"],["حقوق الملكية ÷ الأصول","Equity ÷ assets"],["هامش صافي الربح","Net profit margin"],
    ["السيولة السريعة (Quick Ratio)","Quick ratio"],["إجمالي التكاليف ÷ المبيعات","Total costs ÷ sales"],
    ["رأس المال العامل","Working capital"],["المديونية لحقوق الملكية","Debt-to-equity ratio"],
    ["هامش مجمل الربح","Gross profit margin"],["تغطية الفوائد","Interest coverage"],
    ["النقدية ÷ الالتزامات قصيرة الأجل","Cash ÷ current liabilities"],
    ["النسبة التشغيلية","Operating ratio"],["استيراد / تكاليف دولارية","Imports / USD costs"]
  );
  pairs.push(
    ["زر تبديل اللغة","Switch language"],["تحميل شركة تجريبية","Load sample company"],
    ["نظام معلومات الشركات الناشئة المصرية","Egyptian Startup Intelligence System"],
    ["استخدم البيانات التي تمت مراجعتها في FinChat","Use reviewed data in FinChat"],
    ["أعمدة ورقة العمل","worksheet columns"],["عنوان الملف أو تأكيد المستخدم","workbook title or user confirmation"],
    ["بيانات الورقة أو تأكيد المستخدم","worksheet metadata rows or user confirmation"],
    ["تم تحديد الورقة ","Sheet '"],[" كقائمة مالية، لكن لم تُعثر على مبالغ وفترات قابلة للقراءة.","' was identified as a financial statement, but no readable amounts and periods were found."],
    ["المصدر المالي الموحد","Standardized financial statements"],["التحليل المالي الموحد","Standardized financial analysis"]
  );
  pairs.push(
    ["تسجيل الدخول","Log in"],["تسجيل الخروج","Log out"],["إنشاء حساب","Create account"],
    ["سجّل الدخول عشان تحفظ بيانات شركتك ومحادثاتك.","Log in to keep your company data and chats."],
    ["الاسم","Name"],["البريد الإلكتروني","Email"],["كلمة المرور","Password"],["8 حروف على الأقل","At least 8 characters"],
    ["معندكش حساب؟ اعمل حساب جديد","No account? Create one"],["عندك حساب؟ سجّل الدخول","Have an account? Log in"],
    ["محادثات محفوظة","Saved chats"],["محادثات محفوظة…","Saved chats…"]
  );
  pairs.push(
    ["مخاطر التعثر والكاش والسيولة في مكان واحد، في سياق الاقتصاد المصري.","Distress risk, cash, and liquidity in one place, in the context of Egypt's economy."],
    ["ارفع ملف Excel/CSV مالي أو جرّب شركة تجريبية عشان تشوف توقع المخاطر وأسبابه وخطة الكاش.","Upload a financial Excel/CSV file or try a sample company to see the risk forecast, what drives it, and your cash plan."],
    ["جرّب الشركة التجريبية A","Try sample company A"],
    ["ارفع ملف Excel / CSV","Upload Excel / CSV"],
    ["أو جرّب:","Or try:"],
    ["احتمال التعثر المالي","Financial distress risk"],
    ["احتمال التعثر","Distress risk"],
    ["استمرارية السيولة","Cash runway"],
    ["صحة النمو","Growth health"],
    ["إيه اللي بيحرك المخاطر؟","What drives the risk score?"],
    ["أكتر النسب المالية تأثيرًا في رفع أو خفض احتمال التعثر","The financial ratios that raise or lower distress risk the most"],
    ["إزاي بنحسب المخاطر؟","How is risk calculated?"],
    ["موديل LightGBM متدرب على بيانات شركات حقيقية بيقدّر احتمال التعثر من النسب المالية، وتفسير SHAP بيوضح كل نسبة رفعت النتيجة أو قللتها قد إيه.","A LightGBM model trained on real company data estimates the probability of distress from financial ratios. SHAP shows how much each ratio pushed the result up or down."],
    ["النسب اللي بيستخدمها موديل المخاطر، ومؤشرات السيولة والربحية من قوائمك","The ratios the risk model uses, plus liquidity and profitability measures from your statements"],
    ["أثر السيناريو على احتمال التعثر","Scenario impact on distress risk"],
    ["النسبة % (بالسالب للتخفيض، مثلًا ‎-20)","Percent (use a minus sign to reduce, e.g. -20)"],
    ["حمّل بيانات الكاش الأول","Load cash-flow data first"],
    ["حدّد بيانات مشروعك، أو أدخل أرقامك المالية الأساسية عشان تحسب المخاطر فورًا من غير ملف Excel.","Set up your company details, or enter your key financial figures to calculate risk right away without an Excel file."],
    ["تُستخدم لو مفيش قائمة مالية مرفوعة، عشان نحسب النسب المالية واحتمال التعثر فورًا.","Used when no financial statement is uploaded, to calculate financial ratios and distress risk right away."],
    ["احسب المخاطر الآن","Calculate risk now"],
    ["مثلًا 1,200,000","e.g. 1,200,000"],
    ["مثلًا 140,000","e.g. 140,000"],
    ["مثلًا 420,000","e.g. 420,000"],
    ["مثلًا 190,000","e.g. 190,000"],
    ["مثلًا 950,000","e.g. 950,000"],
    ["مثلًا 520,000","e.g. 520,000"],
    ["مثلًا 430,000","e.g. 430,000"],
    ["مثلًا 260,000","e.g. 260,000"],
    ["مثلًا 180,000","e.g. 180,000"],
    ["مثلًا 120,000","e.g. 120,000"],
    ["مثلًا 150,000","e.g. 150,000"],
    ["مثلًا 1,020,000","e.g. 1,020,000"],
    ["مثلًا 25,000","e.g. 25,000"],
    ["شركة أ — شركة مستقرة بسيولة قوية","Company A — Healthy Liquidity & Growth"],["شركة ب — ضغط سيولة متوسط","Company B — Tight Cash & Watchlist"],["شركة ج — مخاطر مالية متوسطة","Company C — Moderate Distress Risk"],["مفتاح Gemini محتاج إعداد","Gemini key needs setup"],["Gemini · جاهز","Gemini · ready"],["جاهز للمحاكاة ·","Ready to simulate ·"],["استيراد القوائم المالية","Import financial statements"],["مثلاً 50000","e.g. 50,000"],["استعراض الكل ←","View all →"],["مجمل الربح ÷ المبيعات","Gross profit / sales"],["مثلاً: خطة فتح فرع جديد أو الاعتماد على موردين محليين…","e.g. plans to open a new branch or rely on local suppliers…"]
  );
  pairs.push(
    ["لوحة التحكم","Dashboard"],["الكاش والمخاطر بتاعة شركتك في صفحة واحدة.","Your company's cash and risk on one page."],
    ["جرّب سيناريو","Try a scenario"],["اسأل FinChat","Ask FinChat"],
    ["الكاش آخر الخطة","Cash at plan end"],["أقل رصيد كاش","Lowest cash"],["تمويل يرجّعك للحد الأدنى","Funding to get back to the minimum"],["احتمال التعثر (تقديري)","Distress risk (estimate)"],
    ["الموديل متدرب على شركات بولندية، مش مصرية. خد الرقم كمؤشر تقريبي، مش حكم نهائي.","The model was trained on Polish companies, not Egyptian ones. Treat the number as a rough guide, not a verdict."],
    ["موديل LightGBM متدرب على القوائم المالية لشركات بولندية بيقدّر احتمال التعثر خلال سنة من النسب المالية. تفسير SHAP بيوضح كل نسبة رفعت النتيجة أو قللتها قد إيه. السوق المصري مختلف، فالرقم تقريبي.","A LightGBM model trained on the financial statements of Polish companies estimates the chance of distress within a year from financial ratios. SHAP shows how much each ratio pushed the result up or down. The Egyptian market is different, so the number is a rough guide."],
    ["غرفة السيناريوهات","Scenario room"],["غيّر قرار أو أكتر وشوف الكاش هيبقى إزاي جنب الوضع الحالي.","Change one or more decisions and see your cash next to the current plan."],
    ["امسح القرارات","Clear decisions"],["شغّل السيناريو","Run scenario"],["القرارات","Decisions"],
    ["الوضع الحالي","Current plan"],["السيناريو","Scenario"],["حمّل شركة وضيف قرار عشان تشوف الفرق.","Load a company and add a decision to see the difference."],
    ["مسار الكاش","Cash path"],["رصيد نهاية كل شهر في الوضع الحالي والسيناريو","Month-end cash in the current plan and the scenario"],
    ["الفرق بين الوضع الحالي والسيناريو","Current plan vs scenario"],["الجدول الشهري","Monthly table"]
  );
  pairs.push(
    ["الكاش والمخاطر والسوق بتاعة شركتك في مكان واحد.","Your company's cash, risk and market in one place."],
    ["خطة كاش شهرية مبنية على قوائمك المالية","A monthly cash plan built from your own statements"],
    ["احتمال التعثر والنسب اللي بتحركه","Distress risk with the ratios that drive it"],
    ["جرّب قرار وشوف الكاش قبل ما تاخده","Try a decision and see your cash before you make it"],
    ["اعمل حساب عشان تحفظ بيانات شركتك ومحادثاتك.","Create an account to keep your company data and chats."]
  );
  pairs.forEach(([first,second])=>{const arabic=/[\u0600-\u06ff]/.test(first),otherArabic=/[\u0600-\u06ff]/.test(second);if(arabic)add(first,second);else if(otherArabic)add(second,first);else add(first,second);});
  function readStoredLanguage() {
    try {
      const saved = localStorage.getItem(key);
      if (saved === "ar" || saved === "en") return saved;
    } catch {}
    const cookie = document.cookie.split(";").map(part => part.trim()).find(part => part.startsWith("esis_language="));
    const cookieLanguage = cookie?.slice("esis_language=".length);
    if (cookieLanguage === "ar" || cookieLanguage === "en") return cookieLanguage;
    return document.documentElement.lang === "ar" ? "ar" : "en";
  }
  let lang = readStoredLanguage();
  const textPairs=new WeakMap(),attrPairs=new WeakMap(),attrs=["placeholder","title","aria-label","alt","value"];
  const trim=s=>{const a=s.match(/^\s*/)?.[0]||"",b=s.match(/\s*$/)?.[0]||"";return[a,s.slice(a.length,s.length-b.length),b];};
  function lookup(v,current){
    const p=maps[current].get(v);if(p)return p;
    const prefixes=current==="en"
      ? [["Period start for ","بداية الفترة لـ "],["Period end for ","نهاية الفترة لـ "],["Period basis for ","أساس الفترة لـ "],["Period currency for ","عملة الفترة لـ "],["Unit multiplier for ","معامل الوحدة لـ "],["Map ","اربط "],["View source ","عرض المصدر "]]
      : [["بداية الفترة لـ ","Period start for "],["نهاية الفترة لـ ","Period end for "],["أساس الفترة لـ ","Period basis for "],["عملة الفترة لـ ","Period currency for "],["معامل الوحدة لـ ","Unit multiplier for "],["اربط ","Map "],["عرض المصدر ","View source "]];
    for(const [a,b] of prefixes)if(v.startsWith(a))return current==="en"?add(b+v.slice(a.length),v):add(v,b+v.slice(a.length));
    return null;
  }
  const local=p=>p[lang];
  function translateText(n){
    if(n.parentElement?.closest("script,style,textarea,[contenteditable='true']"))return;
    const [a,v,b]=trim(n.nodeValue||"");if(!v)return;
    let p=textPairs.get(n);if(!p){p=lookup(v,lang);if(!p)return;textPairs.set(n,p);}
    const next=a+local(p)+b;if(next!==n.nodeValue)n.nodeValue=next;
  }
  function translateAttrs(el){
    let seen=attrPairs.get(el);if(!seen){seen=new Map();attrPairs.set(el,seen);}
    for(const name of attrs){if(!el.hasAttribute(name))continue;const cur=el.getAttribute(name)||"";let p=seen.get(name);
      if(!p){const [,v]=trim(cur);p=lookup(v,lang);if(!p)continue;seen.set(name,p);}
      const [a,,b]=trim(cur),next=a+local(p)+b;if(next!==cur)el.setAttribute(name,next);
      if(name==="value"&&"value"in el&&el.value===cur)el.value=next;
    }
  }
  function translate(root){
    if(root.nodeType===Node.TEXT_NODE){translateText(root);return;}
    if(root.nodeType!==Node.ELEMENT_NODE&&root!==document)return;
    if(root.nodeType===Node.ELEMENT_NODE)translateAttrs(root);
    const w=document.createTreeWalker(root,NodeFilter.SHOW_TEXT);let n;while((n=w.nextNode()))translateText(n);
    (root===document?document.documentElement:root).querySelectorAll("*").forEach(translateAttrs);
  }
  function updateButton(){
    const b=document.getElementById("language-toggle");if(!b)return;
    b.textContent=lang==="en"?"العربية":"English";
    b.setAttribute("aria-label",lang==="en"?"Switch to Arabic":"التبديل إلى الإنجليزية");
    b.setAttribute("title",lang==="en"?"Switch language to Arabic":"Switch language to English");
  }
  function persistLanguage(language) {
    try { localStorage.setItem(key, language); } catch {}
    try { document.cookie = "esis_language=" + language + "; Path=/; Max-Age=31536000; SameSite=Lax"; } catch {}
  }
  function setLanguage(next,persist=true){
    lang=next==="ar"?"ar":"en";document.documentElement.lang=lang;document.documentElement.dir=lang==="ar"?"rtl":"ltr";
    if(persist)persistLanguage(lang);
    translate(document);updateButton();window.dispatchEvent(new CustomEvent("esis-language-change",{detail:{language:lang}}));
  }
  window.ESISLocale={t(ar,en){return local(add(ar,en));},get currentLanguage(){return lang;},setLanguage};
  document.documentElement.lang=lang;document.documentElement.dir=lang==="ar"?"rtl":"ltr";
  function start(){
    translate(document);updateButton();
    document.getElementById("language-toggle")?.addEventListener("click",()=>setLanguage(lang==="en"?"ar":"en"));
    new MutationObserver(rs=>{for(const r of rs){if(r.type==="childList")r.addedNodes.forEach(translate);else if(r.type==="characterData")translateText(r.target);else if(r.type==="attributes")translateAttrs(r.target);}})
      .observe(document.documentElement,{subtree:true,childList:true,characterData:true,attributes:true,attributeFilter:attrs});
    window.addEventListener("pageshow",()=>{const saved=readStoredLanguage();if(saved!==lang)setLanguage(saved,false);else{translate(document);updateButton();}});
    window.addEventListener("storage",e=>{if(e.key===key&&e.newValue)setLanguage(e.newValue,false);if(e.key==="esis.theme")document.documentElement.dataset.theme=e.newValue==="dark"?"dark":"light";});
    try{const saved=localStorage.getItem("esis.theme");document.documentElement.dataset.theme=saved==="dark"||saved==="light"?saved:(matchMedia("(prefers-color-scheme: dark)").matches?"dark":"light");}catch{document.documentElement.dataset.theme=matchMedia("(prefers-color-scheme: dark)").matches?"dark":"light";}
  }
  if(document.readyState==="loading")document.addEventListener("DOMContentLoaded",start,{once:true});else start();
})();