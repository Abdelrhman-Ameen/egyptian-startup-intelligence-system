"""Build the Arabic review and executed comparative notebook from saved audits."""
from pathlib import Path
import base64
import hashlib
import html
import json
import os
import sys
import textwrap
import pandas as pd
import numpy as np
import nbformat
from nbclient import NotebookClient
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from audit_all_datasets import ROOT,OUT,TABLE,FIG,save_json

SOURCES={
 'spain':('Zenodo','https://doi.org/10.5281/zenodo.10607031'),
 'poland':('UCI Poland','https://archive.ics.uci.edu/dataset/365/polish+companies+bankruptcy+data'),
 'taiwan':('UCI Taiwan','https://archive.ics.uci.edu/dataset/572/taiwanese+bankruptcy+prediction'),
 'cb2013':('Crunchbase 2013 mirror','https://www.kaggle.com/datasets/justinas/startup-investments'),
 'outcomes':('Crunchbase Outcomes mirror','https://www.kaggle.com/datasets/yanmaksi/big-startup-secsees-fail-dataset-from-crunchbase'),
 'investments':('Crunchbase Investments mirror','https://www.kaggle.com/datasets/arindam235/startup-investments-crunchbase'),
 'success':('Startup Success mirror','https://www.kaggle.com/datasets/manishkc06/startup-success-prediction'),
 'idea':('IdeaProof methodology','https://ideaproof.io/startup-failure-database/methodology'),
 'yc':('YC OSS API','https://github.com/yc-oss/api'),
 'macro':('WDI exchange-rate definition','https://databank.worldbank.org/metadataglossary/world-development-indicators/series/PA.NUS.FCRF'),
 'rates':('WDI lending-rate definition','https://databank.worldbank.org/metadataglossary/world-development-indicators/series/FR.INR.LEND'),
 'wework':('WeWork SEC filing','https://www.sec.gov/Archives/edgar/data/1813756/000119312524159419/d803133dex993.htm'),
 'grab':('Grab 2024 results','https://investors.grab.com/news-and-events/news-details/2025/Grab-Reports-Fourth-Quarter-and-Full-Year-2024-Results-2025-v9rBPVmWY5/default.aspx'),
 'n26':('N26 US exit statement','https://n26.com/en-it/press/press-release/n26-to-discontinue-us-operations'),
 'pipeline':('scikit-learn: leakage and preprocessing','https://scikit-learn.org/stable/common_pitfalls.html')}

def section(key,title,question,decision,paragraphs,tables,figures,sources):
    return dict(key=key,title=title,question=question,decision=decision,paragraphs=paragraphs,tables=tables,figures=figures,sources=sources)

def review_sections():
    return [
 section('spain','1. Spain Technology Ventures','هل خصائص شركات التكنولوجيا الإسبانية المشاركة في استبيان 2009 مرتبطة باستمرارها لحد 2014؟','نحتفظ بالتحليل كدراسة تاريخية. نوقف تحسين مودلز المشروع على المصدر ده.',[
 '175 سجلًا و47 عمودًا، لكن النتيجة معروفة لـ150 شركة فقط: 110 استمروا و40 لم يستمروا. الـ25 الباقيين مجهولي النتيجة. نسبة عدم الاستمرار بين المعلومين 26.7%، ومش معدل فشل كل الشركات الإسبانية أو المصرية.',
 '29 عمودًا درجات استبيان عن المعرفة، الشركاء، التعليم والخبرة، الابتكار، والتوسع والأداء. عندنا 8 معلومات وصفية، ونتيجتان لسنة 2014، و8 مؤشرات مالية تخص 2008 و2014. درجات الاستبيان مش نسب نمو ولا سنوات خبرة ولا مبالغ تمويل. عمر الشركة ووحدات بعض الأرقام المالية لسه محتاجين توثيق.',
 'فيه 1,022 قيمة ناقصة من 8,225 خلية. كود 9999 اتعاملنا معاه كقيمة ناقصة حسب تعريف SPSS، مش كرقم حقيقي. حذف أي صف ناقص يسيب 34 شركة فقط، وكلهم من الشركات اللي استمرت؛ ده يزيل الفئة اللي بنحاول نفهمها.',
 'التجربة السابقة استخدمت 9 مدخلات، و5 folds اتكرروا 10 مرات. Logistic Regression حقق متوسط AUC حوالي 0.602 وAP حوالي 0.377، مقابل prevalence=0.267. الـensemble ما حسّنش النتيجة. المقارنة داخل نفس العينة، مش اختبار مستقل على مصر.',
 'الاستبيان اتجمع في 2009، وفيه أسئلة عن التأسيس والأداء لحد 2008. نتيجة الاستمرار تخص 2014. العينة مش بتمثل الشركات اللي خرجت قبل المشاركة في الاستبيان، ومش بتفصل أثر الأزمة الاقتصادية عن أثر الإدارة. استخدام بيانات 2014 كمدخلات لتوقع 2014 تسريب للمستقبل.',
 'الـsimulation الممكن هنا هو تغيير مدخلات الموديل ورؤية تغيّر درجته فقط، وده محدود القيمة مع ضعف الإشارة وعدم وضوح مقاييس الاستبيان. لا يثبت إن توظيف شخص إضافي أو زيادة الابتكار هتزود الاستمرار. مفيش cash balance أو monthly burn أو تكلفة قرار تسمح بمحاكاة تشغيلية.'],
 [('spain_columns.csv','قاموس الأعمدة وفحص القيم',15)],['spain_overview.png'],['spain']),
 section('poland_5year','2. Polish Companies Bankruptcy','هل النسب المحاسبية مرتبطة بإفلاس الشركة بعد أفق محدد من سنة لخمس سنوات؟','أفضل مرشح متاح لتجربة ML مالية منفصلة، بشروط واضحة. ليس موديل فشل ستارتابس مصرية جاهزًا.',[
 'المصدر 43,405 صف قوائم مالية في 5 ملفات، وكل ملف فيه 64 مدخلًا وclass. دي صفوف سجلات، مش عدد شركات فريدة مؤكد. مفيش company ID أو سنة تقويمية لكل صف، وبالتالي لا نقدر نضمن فصل نفس الشركة عبر الزمن أو نعمل اختبار زمني حقيقي.',
 'اسم الملف مضلل: 1year هو أفق 5 سنوات، و2year أفق 4، و3year أفق 3، و4year أفق 2، و5year أفق سنة واحدة. عدد الإفلاسات ونسبتها مختلف بين الملفات. ما نجمعهمش ونعتبرهم نفس الـtarget، ولا نعتبر مخرجات مودلزهم منحنى بقاء متسقًا لنفس الشركات.',
 'المصدر يذكر شركات مفلسة من 2000–2012 وشركات مستمرة جرى تقييمها من 2007–2013. اختلاف الفترات بين الفئات ممكن يخلي بعض الإشارة مرتبطة بفترة التسجيل والاقتصاد. نفس مشكلة القِدم موجودة هنا؛ الحجم الأكبر لا يلغيها.',
 'في ملف أفق سنة واحدة عندنا 5,910 صفوف، منها 410 إفلاس، أي 6.94%. فيه 60 صفًا مكررًا بالمدخلات نفسها. حافظنا على نفس متجه المدخلات في fold واحدة. لم نجد متجهات متطابقة حرفيًا بين الملفات الخمسة، لكن ده لا ينفي وجود نفس الشركة بقوائم مختلفة.',
 'النقص الإجمالي في المدخلات قليل نسبيًا، حوالي 1.23% في ملف السنة الواحدة، لكنه مركز: Attr37 ناقص 43.1%. حذف الصفوف الناقصة يسيب 3,031 صفًا و102 إفلاس فقط من أصل 410. وفي Attr21 النقص 24.15% عند المفلسين مقابل 0.073% عند غير المفلسين. طريقة النقص نفسها تحمل معلومات عن الـlabel.',
 'أقوى الفروق الوصفية مرتبطة بالربحية مقابل الالتزامات، وبالهوامش الربحية؛ اتجاهها أقل عند الشركات المفلسة. اختبرنا كل الأعمدة رقميًا، وحسبنا أحجام أثر واختبارات مع تصحيح تعدد المقارنات. دي ارتباطات، وليست إثباتًا إن تغيير نسبة واحدة سيمنع الإفلاس.',
 'HistGradientBoosting على الـ64 مدخلًا حقق في أفق سنة AUC=0.959 وAP=0.802. لكن missingness-only حقق AUC=0.758 وAP=0.471 من غير قراءة القيم المالية نفسها. وتجربة 13 نسبة أقرب لمدخلات مالية بسيطة نزلت لـAUC=0.812 وAP=0.321. لذلك رقم 0.959 لا يصف بالضرورة المنتج اللي المستخدم يقدر يملأ مدخلاته.',
 'اختبارات الاتساق المحاسبي نجحت تقريبًا بالكامل لبعض العلاقات، مثل رأس المال العامل مقابل الأصول والخصوم الجارية. علاقات أخرى لم تتطابق في كل الصفوف، مثل نسبة صافي الربح مضروبة في مقياس المبيعات إلى الأصول. ده يستلزم مراجعة تعريف gross/net sales وبنود الالتزامات، وليس تعديل الأرقام تلقائيًا.',
 'ممكن نستخدمها في نموذج بحثي لحساسية درجة التعثر تجاه مجموعة نسب مالية متسقة. لو المستخدم يضيف تمويلًا أو يسدد دينًا، لازم نعيد حساب النقد والأصول والالتزامات وحقوق الملكية والنسب التابعة معًا. تحريك ratio واحدة وترك الباقي ثابت ممكن ينتج شركة محاسبيًا مستحيلة. يلزم توحيد تعريف المدخلات واختبار خارجي ومعايرة قبل عرض نسبة إفلاس حقيقية.'],
 [('poland_horizons.csv','الملفات وآفاقها وتوازن الفئات',10),('poland_5year_associations.csv','أكبر الفروق بين الفئتين',10),('poland_ratio_identity_audit.csv','فحوص العلاقات المحاسبية',25)],['poland_5year_overview.png','poland_horizons.png','poland_missingness_control.png'],['poland']),
 section('taiwan','3. Taiwanese Bankruptcy','هل مؤشرات القوائم المالية تميّز سجلات الإفلاس في عينة الشركات التايوانية؟','Benchmark مالي للمقارنة. أضعف من بولندا كمدخل مباشر لواجهة simulation بسبب المقاييس غير الموثقة.',[
 '6,819 صفًا، 95 مدخلًا وBankrupt? كهدف. عندنا 220 إفلاس فقط، أي 3.23%، مقابل 6,599 غير مفلسة. التنبؤ دائمًا بعدم الإفلاس يدي accuracy=96.77% واستدعاء الإفلاس صفر؛ لذلك الدقة وحدها هنا مضللة.',
 'المصدر يعود إلى 1999–2009، وليس 2020؛ 2020 سنة إتاحة البيانات. تعريف الإفلاس مرتبط بقواعد سوق تايوان. الملف لا يحتوي على هوية شركة أو سنة صف أو تاريخ إغلاق يسمح باختبار زمني مستقل. لا نضع أفق 12 شهرًا من عندنا.',
 'مفيش قيم ناقصة أو صفوف متطابقة بالكامل، لكن ده لا يعني أن الوحدات جاهزة للاستخدام. 71 مدخلًا تقع كل قيمها بين 0 و1، وفي 24 مدخلًا قيم أكبر من مليون. Current Ratio وسيطه حوالي 0.0106 لكن أقصى قيمة 2.75 مليار. لا توجد معاملات تحويل واضحة تتيح تحويل نسبة مالية من المستخدم إلى نفس مقياس التدريب.',
 'Net Income Flag ثابت على 1، وبالتالي لا يضيف تمييزًا. فيه تكرار وتعالق شديد بين نسب عديدة؛ مثل Current Liabilities/Liability وCurrent Liability to Liability. Debt ratio وNet worth/Assets لهما ارتباط رتبي −1 في الملف. لازم نحافظ على العلاقات دي في أي تجربة تغيير مدخلات.',
 'أكبر الفروق الوصفية تشمل الأرباح للسهم، صافي الدخل مقابل الأصول، والأرباح المحتجزة. HistGradientBoosting على 95 مدخلًا حقق AUC=0.942 وAP=0.445، لكن عند threshold=0.5 استرجع نحو 52% من حالات الإفلاس ودقة إنذاراته نحو 43%. الرقم العالي في ROC-AUC لا يساوي 94% احتمالية صحيحة لكل شركة.',
 'على 9 مؤشرات محاسبية مختارة مسبقًا، Logistic Regression حقق AUC=0.932 وAP=0.370. النتيجة تدعم وجود إشارة مالية، لكنها لا تحل غياب التحويلات والوحدات واختبار السوق المستهدف. ما نستنتجش من تجربتين إن اختيار المدخلات ده هو الأفضل نهائيًا.',
 'لا ندمج صفوف تايوان وبولندا لمجرد إن الهدف في الاتنين اسمه bankruptcy. تعريف الهدف، الفترة، مقاييس المدخلات والعينة مختلفين. دور تايوان المناسب: مقارنة منهجيات التعامل مع عدم التوازن والارتباطات والتفسير، مع تعليق الربط بمدخلات المستخدم لحد توثيق التحويلات.'],
 [('taiwan_columns.csv','كل المدخلات ومقاييسها',15),('taiwan_correlations.csv','الأعمدة الأكثر ترابطًا',12),('taiwan_associations.csv','الفروق الوصفية بين الفئتين',10)],['taiwan_overview.png'],['taiwan']),
 section('crunchbase_2013','4. Crunchbase 2013','ما تاريخ التمويل والأحداث المسجّلة؟ وهل نستطيع تكوين سؤال عن جولة تمويل تالية خلال سنة؟','أفضل بنية تاريخية بين مصادر الستارتابس الموجودة، لكن نتيجة تجربة التمويل ضعيفة وحقوق المصدر الأصلي غير محسومة.',[
 '196,553 سجل شركة ×40 عمودًا في objects، ومعاهم جداول أحداث مترابطة. النطاق الموسع للمشروع فيه 9,265 شركة، منهم 170 closed. مصر فيها 72 شركة وحالة closed واحدة. الملف الأصلي يشمل كيانات أخرى؛ ما حسبناش الأشخاص والصناديق كشركات.',
 'الحالات عالميًا: 183,441 operating، و9,394 acquired، و2,584 closed، و1,134 IPO. نسبة closed هنا ليست معدل فشل مجتمع الستارتابس؛ التغطية والتحديث والاختيار غير متوازنين. الشركات العاملة سنة التصدير ليست ناجحة إلى الأبد.',
 'الدولة ناقصة في 55.23%، والتأسيس ناقص في 53.59%، والقطاع ناقص في 37.33%. التمويل الإجمالي ليس فيه NaN، لكن فيه 168,679 صفرًا. الصفر لا يكفي لإثبات أن الشركة لم تُموّل؛ قد يعني عدم وجود مبلغ مسجل.',
 'كل الـ2,584 closed لها تاريخ إغلاق، وهي نقطة أقوى من Outcomes. لكن فيه 36 سجلًا بحالة أخرى وله closed_at، و44 تاريخ إغلاق قبل التأسيس، و93 شركة آخر تمويلها بعد تاريخ الإغلاق. لا نحول العمر إلى survival duration قبل مراجعة الحالات دي. حوالي 46% من تواريخ التأسيس المعروفة تقع يوم 1 يناير؛ دقة اليوم غالبًا أقل مما يوحي شكل التاريخ.',
 'جدول funding_rounds فيه 52,928 جولة مرتبطة بـ31,939 معرّفًا. 46,928 مبلغًا موجبًا و6,000 صفر، و248 تاريخًا ناقصًا. فيه 269 تكرارًا لمجموعة الشركة/اليوم/نوع الجولة، وهي مرشحة للمراجعة وليست كلها تكرارًا خاطئًا مؤكدًا. الاستثمار في جولة يظهر مرة لكل مستثمر في investments؛ جمع مبلغ الجولة بعد join بدون تجميع سليم يضاعف الأموال.',
 'الـvaluation ضعيف جدًا: 31 جولة فقط بقيمة pre-money موجبة، و1,194 بقيمة post-money موجبة. ده لا يكفي لبناء موديل تقييم عام. وجود اسم العمود لا يعني وجود بيانات تدريب مفيدة.',
 'بنينا فحصًا لجولة أخرى مسجلة خلال 12 شهرًا بعد أول يوم تمويل مسجل. بعد اشتراط دولة معروفة وعمر شركة بين 0 و15 سنة، عندنا 16,751 مرشحًا و3,320 نتيجة موجبة، منهم 1,043 في النطاق الموسع و128 موجبة. دي عينة بحثية منتقاة؛ غياب الجولة الثانية يعني لا توجد جولة في الملف، وليس إثبات عدم التمويل.',
 'درّبنا على أول جولات 2000–2009، وتركنا 2010 فجوة، واختبرنا على 2011–12 ديسمبر 2012. التدريب 7,104 شركات والاختبار 7,095. المدخلات: مبلغ أول جولة مسجل، عمر الشركة وقتها، الدولة والقطاع. HGB حقق AUC=0.583 وAP=0.292 عالميًا؛ إقليميًا/ناميًا 451 شركة و64 موجبة، AUC=0.542 وAP=0.170 مقابل prevalence=0.142.',
 'الاختبار ده زمني حسب تاريخ الحدث لكنه ليس backtest حقيقيًا متاح المعلومات: معظم الجولات أضيفت للقاعدة بعد وقت وقوعها، والدولة والقطاع ليس لهما نسخ تاريخية. آخر جولة مسجلة 12 ديسمبر 2013 لا يثبت اكتمال الرصد لليوم ده. النتيجة الحالية لا تدعم إدخال توقع التمويل في المنتج كخدمة موثوقة.',
 'يفيد في دراسة تاريخ التمويل، تكوين أمثلة شركات، وتصميم schema للأحداث. ممكن تطوير بحث عن جولة تالية لاحقًا بعد تنظيف الأحداث والتحقق من الرصد والحقوق. لا يملك cash balance أو monthly costs أو customer panel لتقدير أثر خفض المصروفات أو زيادة الإعلانات.'],
 [('crunchbase_2013_columns.csv','التغطية لكل عمود',15),('cb2013_funding_by_type.csv','أنواع الجولات والمبالغ الموجبة',15),('funding_temporal_benchmark.csv','نتيجة الاختبار الزمني المشروط',10)],['crunchbase_2013_overview.png','funding_temporal_comparison.png'],['cb2013']),
 section('crunchbase_outcomes','5. Crunchbase Outcomes','كيف تختلف حالة الشركات المسجلة وتمويلها حسب البلد والقطاع في لقطة المصدر؟','تحليل وصفي ومرجع تاريخي. ليس dataset جاهزًا لاحتمال فشل خلال 12 أو24 شهرًا.',[
 '66,368 صفًا و14 عمودًا أصليًا. الملف المحلي ذي الـ21 عمودًا يحتوي على أعمدة جغرافية مشتقة، وليس 21 متغيرًا أصليًا مستقلًا. الحالات: 53,034 operating، و6,238 closed، و5,549 acquired، و1,547 IPO. النطاق الموسع 6,184 شركة بينها 395 closed؛ مصر 36 وكلها operating.',
 'الحقول الأساسية اسم وموقع وقطاع، إجمالي التمويل وعدد الجولات، والتأسيس وأول وآخر تمويل. لا يوجد closed_at أو تاريخ قياس موحد لكل feature أو سنة نتيجة ثابتة. company status لقطة عند التصدير، وليس target مستقبليًا محدد الأفق.',
 'التمويل ناقص 19.26%، والتأسيس 22.93%، والدولة 10.48%. فيه 3,766 أول تمويل قبل تاريخ التأسيس. وجدنا تواريخ تأسيس تصل إلى سنة 2914 وآخر تمويل يصل إلى 2115، وأول تمويل في 1014. الحالات تتراجع للمصدر أو تُستبعد من الحساب الزمني؛ لا نصحح السنة بالتخمين.',
 'category_list تحتوي 27,296 تركيبة نصية؛ مش 27,296 قطاعًا اقتصاديًا مستقلًا. لازم نفك القوائم المتعددة أو نبني taxonomy. التعامل مع كل النصوص كفئات منفصلة ممكن يسبب ندرة وتعلّم أسماء الشركات بصورة غير مباشرة.',
 'النسخة فيها 37,296 permalink مطابقًا مع Crunchbase 2013 بعد توحيد بادئة الرابط، و48,706 مطابقًا مع Investments. الاختلاف في status ممكن يكون تحديثًا زمنيًا أو نقصًا، فلا نصوّت بين النسخ ونعتبر الأغلبية حقيقة.',
 'تعمدنا عدم تقديم score تنبؤي جديد لمجرد وجود status. مجموع التمويل وعدد الجولات يتراكموا عبر عمر الشركة، وقد يكونوا نتيجة الاستمرار نفسه. تدريبهم ضد الحالة النهائية قد يميّز شركات قديمة وغنية بالبيانات، وليس فرصة بقاء شركة جديدة.',
 'يفيد في مراجعة التغطية والقطاعات وأنماط التمويل التاريخية، بعد فحص الحقوق. لو السؤال «هل رفع التمويل الإجمالي يقلل الفشل؟»، المصدر لا يثبت الاتجاه السببي ولا يدعم قرارًا شخصيًا بالمبلغ المناسب.'],
 [('crunchbase_outcomes_columns.csv','نقص البيانات وتنوع القيم',14),('crunchbase_outcomes_status_funding.csv','التمويل حسب الحالة: مقارنة وصفية',10)],['crunchbase_outcomes_overview.png'],['outcomes']),
 section('crunchbase_investments','6. Crunchbase Investments','ما أنواع التمويل والمراحل المسجلة للشركات، وما الاختلافات التاريخية بينها؟','مصدر مساعد لتحليل التمويل وإثراء السجلات، مع أولوية أقل لأنه يتداخل بشدة مع Outcomes.',[
 'الملف الخام فيه 54,294 صفًا، منهم 4,856 صفًا فارغًا بالكامل. بعد فصل الفراغات: 49,438 سجل شركة ×39 عمودًا؛ مش 49 ألف جولة مستقلة. النطاق الموسع 4,105 شركات، ومصر 23 كلها operating.',
 'الحالات: 41,829 operating، و3,692 acquired، و2,603 closed، و1,314 حالة ناقصة. التمويل الإجمالي ناقص في 8,531 سجلًا، أي 17.26%. فيه رابطان مكرران على مستوى permalink، رغم عدم وجود صفوف متطابقة بالكامل.',
 'الأعمدة تشمل seed وventure وangel وdebt financing وgrant وغيرها، بجانب round_A إلى round_H. مجموع أنواع التمويل يطابق الإجمالي في كل الـ40,907 سجلًا ذي مبلغ معروف. لكن جولات A/B/C جزء من تمويل venture؛ جمعهم جميعًا مع venture يؤدي إلى العد مرتين.',
 'الـ8,531 سجلًا مجهول التمويل لديهم كل مبالغ أنواع التمويل صفرًا. دي علامة قوية إن أصفار النوع هنا قد تعني غياب المبلغ، وليس دليلًا على صفر تمويل. القيم النصية مثل 17,50,000 اتقرت بإزالة الفواصل، مع الحفاظ على المصدر الخام.',
 'فيه 2,745 تمويلًا أولًا قبل التأسيس، وتواريخ تمويل تصل لسنة 0001. التواريخ المعتبرة تتركز في فترة قديمة لحد 2014/2015. سنة رفع الملف على Kaggle مش تاريخ القياس المالي.',
 '48,706 من الـ49,438 سجلًا لهم permalink مطابق في Outcomes؛ تقريبًا 98.5% من الصفوف. لا نعتبر ضم النسختين مضاعفة لحجم التدريب، ولا ندرب على واحدة ونختبر على الأخرى من غير منع تداخل الشركات.',
 'نقدر نستخدمه لوصف مزيج التمويل التاريخي ومراجعة schema، لكن لا نعرف تكلفة الدين الفعلية أو النقد المتبقي أو شروط الجولة أو تقييم الشركة بشكل كافٍ لمحاكاة runway أو dilution. سنحتاج أرقام المستخدم وافتراضات واضحة للحساب.'],
 [('crunchbase_investments_columns.csv','قاموس التغطية',15),('crunchbase_investments_status_funding.csv','الحالة والتمويل',10)],['crunchbase_investments_overview.png'],['investments']),
 section('startup_success','7. Startup Success Prediction','داخل عينة منتقاة انتهت بالاستحواذ أو الإغلاق، هل نقدر نميّز النتيجتين؟','نستبعده من تدريب المنتج ومن الاختبار المستقل. نحتفظ به كمثال واضح على تسرب المعلومات وانتقاء العينة.',[
 '923 صفًا و49 عمودًا، لكن 922 معرّف شركة فقط. 597 acquired و326 closed. لا توجد شركات operating. labels نسخة مطابقة لتعريف status: الاستحواذ 1 والإغلاق 0. الاستحواذ لا يساوي بالضرورة نجاحًا اقتصاديًا، ولا يمثل استمرار الشركة المستقلة.',
 'كل الـ923 سجلًا موجودة بمعرّفاتها في Crunchbase 2013 وبنفس الحالة. بالتالي ده مصدر مشتق من جزء من العينة، وليس دليلًا مستقلاً. التجربة الجديدة جمّعت الصفوف حسب company ID قبل التقسيم.',
 'فيه 46 عمرًا سالبًا عند أول تمويل، و13 عند آخر تمويل، و3 تواريخ إغلاق قبل التأسيس، و17 آخر تمويل بعد الإغلاق. بعض أعمدة الموقع مكررة، وid مطابق لـobject_id، وأعلام القطاع والولاية مشتقة من فئات موجودة أصلًا.',
 'closed_at موجود لكل الـ326 شركة المغلقة، وموجود أيضًا لـ9 شركات مستحوذ عليها. قاعدة «يوجد تاريخ إغلاق» وحدها تعطي AUC=0.992، لكنها قراءة للنتيجة، مش تنبؤ. إدخال labels عند توقع status هو نفس الخطأ بشكل مباشر.',
 'بعد حذف حقول النتيجة المباشرة، المدخلات التراكمية مثل آخر تمويل وعدد milestones والعلاقات حققت AUC حوالي 0.797 في HGB. عند تقليل المدخلات إلى عمر أول تمويل والقطاع والولاية، انخفض إلى نحو 0.583. كلا التجربتين مشروط بعينة acquired/closed ولا يقدّر خطر فشل شركة عاملة اليوم.',
 'لا نستخدم عمر آخر تمويل أو milestones المتأخرة كأنها كانت متاحة عند التأسيس. ولا نستخدمه لتسويغ أن 3 مودلز أو ensemble حققوا نسبة نجاح عالية؛ المشكلة في تعريف السؤال وتوقيت المعلومة، وليست اختيار الخوارزمية.'],
 [('startup_success_duplicate_entities.csv','معرّف الشركة المكرر',5),('startup_success_columns.csv','الأعمدة ومراجعة التغطية',15)],['startup_success_overview.png'],['success']),
 section('ideaproof','8. IdeaProof Failure Candidates','ما القصص والأحداث المرتبطة بتعثر شركات، وأيها يمكن تحويله إلى مثال موثق؟','مصدر لاكتشاف أمثلة للـRAG والتحقق من أحداث. لا يصلح وحده لتدريب failure classifier أو حساب معدل فشل.',[
 'النسخة المحلية من 8 أكتوبر فيها 1,028 سجلًا ×15 عمودًا. فيها قصص تعثر وإغلاق وخروج من سوق وهبوط تقييم، وليست cohort بها شركات معرضة للخطر ومتابعة وناجون. سنة failed المسجلة تمتد من 2000 إلى2026.',
 'عند توحيد حالة الحروف فقط يظهر 21 اسمًا مكررًا، رغم أن slugs مختلفة. أسماء الدول غير موحدة: USA وUnited States مثلًا. 49 دولة ناقصة، و135 قيمة تمويل ناقصة، و693 peak valuation ناقصة، و799 employees_at_peak ناقصة.',
 'فيه 1,006 نصوص مختلفة لسبب الفشل في 1,028 سجلًا؛ التعامل معها كـ1,006 class للتدريب غير منطقي. نحتاج taxonomy ومراجعة بشرية، مع حفظ النص الأصلي وعدم تحويل تفسير الكاتب إلى حقيقة سببية مؤكدة.',
 'الفحص النصي وجد كلمات عن البيع/الاستحواذ في 160 سجلًا، وعن التقييم أو down-round في47، وإشارات لعملات غير الدولار في75. دي flags متداخلة للمراجعة، وليست أعدادًا مؤكدة لأنواع الأحداث. مثال MilkRun: الحقل يقول USD millions بينما النص يذكر AUD$75M؛ لا نجمع الرقم باعتباره دولارات أمريكية موثقة.',
 'عملنا 3 spot checks بمصادر أولية: Grab لديها failed=2024 في الملف لكنها نشرت نتائج تشغيلية لذلك العام؛ WeWork خرجت من Chapter11 في2024 بعد إعادة هيكلة؛ N26 US خروج من السوق الأمريكي وليس إغلاق الشركة الأم. كمان قيمة تمويل N26 في الملف تحتاج مراجعة أمام تصريح الشركة. لم نتحقق يدويًا من كل الـ1,028 سجلًا.',
 'النسخة المحلية لا تحتوي أعمدة per-fact source أو event_type موثقة، رغم أن صفحة المنهجية الحالية تشرح تمييز الإغلاق عن التعثر وهبوط القيمة. لا نفترض أن توضيح الموقع الحالي يصلح تلقائيًا السجلات القديمة.',
 'مفيد للـRAG بعد التحقق: مثال على مخاطرة الاعتماد على تمويل متواصل، توسع غير ناجح، أو تكلفة خدمة غير مستدامة. لا نخلطه مباشرة مع YC Active لتكوين فشل/نجاح؛ عندها قد يتعلم الموديل اختلاف المصدر وطريقة الكتابة بدل المخاطر. لا توجد مجموعة مقارنة متجانسة تسمح بتقدير أثر القرار أو معدل الفشل.'],
 [('ideaproof_primary_source_spot_checks.csv','أمثلة تحقق بمصادر أولية',5),('ideaproof_columns.csv','تغطية الحقول',15)],['ideaproof_overview.png'],['idea','grab','wework','n26']),
 section('yc','9. YC Company Profiles','ما الشركات والقطاعات والدفعات والحالات المعلنة في لقطة دليل YC؟','سجل شركات ومقارنات وصفية ومصدر معرفة. البيانات الحالية ليست panel لتوقع النمو أو الإغلاق.',[
 '6,279 profile ×29 حقلًا أصليًا في JSON المحلي. الملفات الإقليمية فيها أعمدة اختيار مشتقة إضافية. عندنا 4,341 Active، و1,086 Inactive، و829 Acquired، و23 Public. النطاق الموسع 664 مرشحًا حسب الموقع؛ مصر 15: 14Active و1Inactive.',
 'الموقع ممكن يذكر أكثر من بلد أو Remote، ولذلك الاختيار الإقليمي مرشح يحتاج مراجعة، وليس بلد تأسيس قانوني مؤكدًا. كل العينة شركات YC منشورة؛ اختيار accelerator نفسه يمنع تعميم النسب على كل الشركات الجديدة.',
 'حجم الفريق ناقص في110 سجلات، وصفر في137، وسالب فيسجل واحد. القيمة current team_size لا تثبت حجم الفريق وقت دخول الدفعة. isHiring وtop_company وstage حقول وقت اللقطة، وقد تكون متأثرة بالنجاح أو الحالة الحالية.',
 'الدفعات من2005 إلى2027، وفيه دفعات مستقبلية بالنسبة لتاريخ سحب2026. ما نعتبرش batch_year هو founded_year، ولا launched_at تاريخ التأسيس القانوني. مفيش closed_at. Inactive حالة دليل تحتاج تحقق، وليست تلقائيًا bankruptcy أو shutdown مؤكدًا.',
 'الرسم حسب سنة الدفعة يوضح زيادة الحالات غير النشطة بين الدفعات الأقدم، لكن دي مش survival curve: مدة الرصد مختلفة وتواريخ الأحداث غير موجودة. تدريب حجم الفريق الحالي ضد الحالة الحالية ممكن يقرأ نتيجة التوقف، مش يتنبأ بيها مسبقًا.',
 'الـAPI غير رسمي ويعرض بيانات عامة من فهرس YC. ما اعتبرناش سهولة التنزيل ترخيصًا واضحًا لإعادة توزيع البيانات. النسخة التي حللناها ثابتة من8 أكتوبر حتى لو العدد الحالي على الموقع أكبر.',
 'الدور المناسب الآن: العثور على أمثلة شركات وقطاعات ووصف منتجات. لو أردنا نمو موظفين12شهرًا أو انتقال حالة، نحتاج snapshots مؤرخة مستقبلًا ومقاييس تاريخية قابلة للمقارنة وتحققًا من الأحداث. لا ننتج معدل نمو من لقطة واحدة.'],
 [('yc_columns.csv','حقول الملفات والتغطية',15),('yc_cohort_status.csv','الحالة بحسب سنة الدفعة',25)],['yc_overview.png','yc_cohort_status.png'],['yc']),
 section('worldbank','10. World Bank WDI','ما السياق الاقتصادي التاريخي للدولة والسنة، وكيف نستخدمه كافتراضات معلنة لسيناريو مالي؟','أقوى مصدر داعم مباشر للـsimulation، بشرط ربطه بتعرض الشركة وأرقامها. ليس موديل فشل أو نمو شركات بمفرده.',[
 'الملف الإقليمي/النامي 19,872 خانة دولة–سنة–مؤشر: 138 اقتصادًا ×36 سنة من1990 إلى2025 ×4 مؤشرات. القيم الموجودة فعليًا16,534؛ عدد الصفوف هنا ليس عدد الشركات ولا عدد ملاحظات فشل.',
 'المؤشرات الأربعة: تضخم أسعار المستهلك، سعر صرف رسمي متوسط الفترة، نمو الناتج المحلي، وفائدة الإقراض. نقص التضخم15.74%، الصرف7.19%، النمو3.58%، وفائدة الإقراض40.68%. وجود المؤشر فيschema لا يعني تغطيته لكل بلد وسنة.',
 'ملف مصر الإضافي يشمل12مؤشرًا و792خانة من1960 إلى2025، منها666قيمة موجودة. فيه144خانة مشتركة مع الملف الموسع وتطابق القيم فيها كامل، فلا نجمعها كبيانات جديدة. آخر فائدة إقراض متاحة لمصر في النسخة هي2024، بينما بعض المؤشرات الأخرى تصل2025.',
 'سعر الصرف هنا متوسط سنوي بوحدة العملة المحلية لكل دولار، وليس سعر اليوم. فائدة الإقراض ليست سعر قرار البنك المركزي ولا سعر قرض المستخدم. تضخم المستهلك ليس الزيادة المؤكدة في تكلفة السحابة أو المرتبات أو واردات كل شركة.',
 'القيم الاقتصادية الكبيرة جدًا قد تكون فترات تضخم مفرط أو إعادة تسمية العملة، وليست أخطاء تحذف آليًا. مقارنة مستوى سعر الصرف بين دولتين لا تعني أن واحدة أكثر خطورة. نستخدم التغير داخل البلد مع مراجعة تغيير وحدات العملة.',
 'الـvintage المحفوظ في النسخة2026-07-13. لو ربطنا به شركات من2013، ممكن تكون الأرقام اتعدلت بعد وقت التنبؤ. اختبار حقيقي يحتاج تاريخ نشر/vintage مناسب، أو يعلن صراحة أن الدراسة تستخدم بيانات منقحة لاحقًا. lag سنة يقلل بعض المشكلة لكنه لا يحل المراجعات اللاحقة كلها.',
 'نستفيد منه في سيناريو زيادة USD/EGP، تغير التضخم، أو ارتفاع تكلفة الدين؛ لكن لازم نعرف حصة المصروفات الدولارية والديون ذات العائد المتغير والتوقيت والتحوط والإيرادات الأجنبية من المستخدم. لا توجد في WDI معلومة تقول إن تضخمًا معينًا يرفع خطر فشل شركة بعينها بنسبة محددة.',
 'لا يمكن إلحاق ماكرو لكل صف في بولندا أوتايوان بدقة لأن سنة كل سجل غير موجودة. وفي Spain الشركات من بلد وفترة واحدة، فإضافة نفس معدل الاقتصاد للجميع لا توفر اختلافًا يتعلم منه الموديل أثره.'],
 [('macro_coverage.csv','التغطية والمؤشرات والوحدات',20),('egypt_macro_2015_2025.csv','بيانات مصر في السنوات الأخيرة داخل النسخة',15)],['worldbank_overview.png','egypt_macro_context.png'],['macro','rates'])]

def question_rows():
    return [
 ('لو قللت المصروفات20%، الـrunway يبقى كام؟','حساب تدفقات نقدية','لا تحتاج تدريبًا على أي مصدر منالعشرة','cash balance، المقبوضات والمدفوعات الشهرية، تكلفة التنفيذ','ممكن الآن بأرقام المستخدم وافتراض ثبات باقي المتغيرات؛ لا يدّعي أثرًا على المبيعات أو احتمال الإفلاس.'),
 ('لو أخذت تمويلًا جديدًا أو عينت موظفين؟','حساب رصيد وتكلفة','الداتا العامة تساعد في أمثلة فقط','قيمة وتاريخ التمويل، رواتب وتكاليف التوظيف، مصروفات ومقبوضات','ممكن حساب أثر النقد المباشر؛ زيادة الإيرادات الناتجة عن التوظيف تحتاج افتراضًا أو بيانات إضافية.'),
 ('لو سعر الدولار بالجنيه زاد30%؟','حساب تعرض للعملة','WDI للسياق التاريخي','مصروفات ومقبوضات كل عملة، أصول وديون أجنبية، تحوط','ممكن كسيناريو مشروط؛ لا نستخدم متوسط WDI السنوي كسعر حي.'),
 ('لو الفائدة زادت نقطتين مئويتين؟','حساب تكلفة دين','WDI خلفية اقتصادية','رصيد الدين، ثابت/متغير، إعادة التسعير، جدول السداد','ممكن حساب التكلفة وفق العقد؛ لا نغير فوائد كل الديون تلقائيًا.'),
 ('لو الأسعار والتكلفة زادت بسبب التضخم؟','حساب سيناريو وافتراضات انتقال أثر','WDI للسياق','تفصيل التكاليف، قدرة تمرير الزيادة للعملاء، تغير الكمية المفترض','ممكن تحت الافتراضات؛ مرونة الطلب وتمرير التكلفة غير متعلّمين من هذه الملفات.'),
 ('هل أحتاج تمويلًا؟ وإمتى ينفد النقد؟','حساب خطة نقدية','لا يوجد company cash-flow panel ضمنالعشرة','cashflow شهري متوقع، حد سيولة آمن، مواعيد مدفوعات ومقبوضات','ممكن كحساب؛ عدم اليقين يُعرض بسيناريوهات معلنة، وليس احتمالًا إحصائيًا مخترعًا.'),
 ('كيف تتغير درجة التعثر عند تغير قوائم الشركة؟','حساسية موديل ارتباطي','Poland أقوى مرشح بحثي؛ Taiwan benchmark','قوائم مالية بنفس تعريف ومقياس التدريب، وإعادة حساب النسب معًا','Prototype مشروط؛ لا يعرض فرق الدرجة كأثر سببي أو نسبة إفلاس مصرية معتمدة.'),
 ('هل الشركة ستغلق خلال24شهرًا؟','تنبؤ محدد الأفق','لا مصدر startup-ready يثبت ذلك الآن','features عند تاريخ قرار، إغلاق موثق، متابعة ونهاية رصد، عينة مستقلة','نؤجل. ملف بولندا ذو أفق سنتين يخص إفلاس شركاته، ولا يثبت صلاحية السؤال للستارتابس المصرية.'),
 ('هل سأحصل على جولة أخرى خلال12شهرًا؟','تنبؤ بأحداث تمويل مسجلة','Crunchbase 2013 مرشح بحثي','تاريخ جولات نظيف، مراقبة تغطية، مدخلات as-of، حقوق واضحة','التجربة الحالية ضعيفة، خصوصًا إقليميًا؛ نؤجل إدخاله كخدمة تنبؤية.'),
 ('ما نسبة نمو الإيرادات أو العملاء بعد سنة؟','تنبؤ نمو','غير متاح بشكل كافٍ ضمنالعشرة','company-period panel للإيراد والعملاء والتكاليف بتوقيت واضح','نؤجل التعلم الإحصائي؛ يمكن حساب سيناريو نمو مفترض بوضوح.'),
 ('ما التقييم المناسب والتخفيف في الملكية؟','تقييم إحصائي أو حساب cap table','قيم valuation المتاحة قليلة جدًا؛ حساب dilution مستقل','pre-money مفترض، مبلغ استثمار، أدوات قابلة للتحويل وoption pool','حساب صفقة بسيطة ممكن. التقييم العادل لا يمكن استنتاجه من31pre-money فقط.'),
 ('ما أمثلة شركات مشابهة ومخاطر القطاع؟','بحث ومقارنة وصفية وRAG','IdeaProof بعد التحقق، YC، Crunchbase تاريخيًا','مصادر مؤرخة، قطاع وبلد ومرحلة، تمييز المثال عن الدليل السببي','مناسب للـRAG. لا نحول نسبة داخل عينة منتقاة إلى معدل فشل عام.')]

def build_extra_charts():
    m=pd.read_csv(TABLE/'missingness_benchmark_results.csv');b=pd.read_csv(TABLE/'benchmark_results.csv')
    a=m.loc[m.model.eq('hist_gradient_boosting')].copy();a['horizon']=[6-int(x.split('file')[1].split('_')[0]) for x in a.experiment]
    c=b.loc[b.model.eq('hist_gradient_boosting')&b.experiment.str.contains('horizon')].copy();c['horizon']=[int(x.split('horizon')[1]) for x in c.experiment]
    fig,ax=plt.subplots(figsize=(9,4),layout='constrained');ax.plot(c.horizon,c.roc_auc,'o-',label='All 64 values + missingness');ax.plot(a.horizon,a.roc_auc,'s-',label='Missingness only');ax.set_ylim(.45,1);ax.set_xlabel('Forecast horizon (years)');ax.set_ylabel('Pooled out-of-fold ROC-AUC');ax.set_title('Poland: data availability itself predicts the label');ax.legend();fig.savefig(FIG/'poland_missingness_control.png',dpi=145);plt.close(fig)
    f=pd.read_csv(TABLE/'funding_temporal_benchmark.csv');f=f.loc[f.model.eq('hist_gradient_boosting')]
    fig,ax=plt.subplots(1,2,figsize=(10,4),layout='constrained')
    for i,col in enumerate(['roc_auc','average_precision']):
        bars=ax[i].bar(f.subset,f[col],color='#596b79');ax[i].bar_label(bars,fmt='%.3f');ax[i].set_ylim(0,1);ax[i].set_title(col.replace('_',' '))
        if i==0:ax[i].axhline(.5,color='gray',ls='--')
        else:ax[i].scatter(f.subset,f.test_prevalence,color='#ac3434',label='Prevalence');ax[i].legend()
    fig.suptitle('Next recorded funding within 12 months: retrospective time split');fig.savefig(FIG/'funding_temporal_comparison.png',dpi=145);plt.close(fig)
    e=pd.read_csv(TABLE/'egypt_macro_2015_2025.csv');fig,axes=plt.subplots(2,2,figsize=(10,6),layout='constrained')
    for ax,(code,label) in zip(axes.flat,[('FP.CPI.TOTL.ZG','CPI inflation (%)'),('PA.NUS.FCRF','Annual mean EGP per USD'),('FR.INR.LEND','Lending rate (%), not policy rate'),('NY.GDP.MKTP.KD.ZG','GDP growth (%)')]):
        ax.plot(e.year,e[code],'o-',color='#596b79');ax.set_title(label);ax.grid(alpha=.15)
    fig.suptitle('Egypt annual context: saved 8 October 2026 extract');fig.savefig(FIG/'egypt_macro_context.png',dpi=145);plt.close(fig)

def example_scenarios():
    rows=[]
    for title,cash,receipts,payments,assumptions in [
      ('Baseline',1000000,200000,300000,'Illustrative EGP amounts. Monthly cash receipts/payments fixed. No financing or one-off costs.'),
      ('Reduce all monthly payments by 20%',1000000,200000,240000,'Receipts unchanged. No severance or implementation cost.'),
      ('Receive 500,000 equity cash now',1500000,200000,300000,'Cash arrives immediately. Monthly cash flows unchanged. Financing is not revenue.'),
      ('Add monthly hiring cost of 50,000',1000000,200000,350000,'No assumed sales uplift. No one-off hiring cost.'),
      ('EGP-per-USD increases 30%; 40% of payments in USD',1000000,200000,336000,'Foreign currency quantities fixed, no FX revenue/hedge. Local payments unchanged.')]:
        burn=payments-receipts;rows.append({'scenario':title,'opening_cash_egp':cash,'monthly_cash_receipts_egp':receipts,'monthly_cash_payments_egp':payments,'net_burn_egp_per_month':burn,'simple_runway_months':cash/burn if burn>0 else np.nan,'assumptions':assumptions})
    frame=pd.DataFrame(rows);frame.to_csv(TABLE/'illustrative_scenarios_NOT_observed_data.csv',index=False)
    assert np.isclose(frame.simple_runway_months.iloc[1],25)
    return frame

def pic(name,caption=''):
    encoded=base64.b64encode((FIG/name).read_bytes()).decode()
    return f'<figure><img src="data:image/png;base64,{encoded}" alt="{html.escape(name)}"><figcaption>{html.escape(caption)}</figcaption></figure>'

def table(name,title,limit=None):
    d=pd.read_csv(TABLE/name)
    if limit:d=d.head(limit)
    for c in d.select_dtypes('float'):d[c]=d[c].round(4)
    return f'<details><summary>{html.escape(title)} — <a href="tables/{name}">الجدول كامل</a></summary><div class="scroll" dir="ltr">{d.to_html(index=False,na_rep="—",border=0)}</div></details>'

def main():
    build_extra_charts();example_scenarios();sections=review_sections();save_json('review_narrative',sections)
    profiles=json.loads((OUT/'profiles.json').read_text(encoding='utf-8'))
    decisions=[]
    for s in sections:
        p=profiles[s['key']];decisions.append({'dataset':s['title'],'primary_rows':p['rows'],'source_columns':p['columns'],'actual_question':s['question'],'decision':s['decision']})
    decisions[1]['primary_rows']=43405
    pd.DataFrame(decisions).to_csv(TABLE/'dataset_decisions.csv',index=False)
    questions=pd.DataFrame(question_rows(),columns=['السؤال','نوع الإجابة','المصدر المناسب','المدخلات المطلوبة','الحكم وحدوده'])
    questions.to_csv(TABLE/'simulation_questions.csv',index=False)
    feature_map=[
      ('Cash runway','Cash balance, monthly cash receipts and payments','Absent as a matched company-period dataset across the ten sources','Collect from user; cash projection, not learned failure probability'),
      ('FX scenario','Currency-specific costs, receipts, debt and hedges','WDI has annual FX context, not company exposure','User provides exposure; recompute each cashflow once'),
      ('Interest scenario','Debt balance, rate type, repricing schedule','WDI lending rate is context only','User loan terms determine actual sensitivity'),
      ('Accounting risk','Comparable accounting ratios at a dated observation','Poland raw ratio definitions; Taiwan scale transformation unresolved','Conditional research module; validate units and population first'),
      ('Funding event','Round dates and known observation end','Crunchbase 2013 event tables, incomplete/backfilled','Historical recorded-event research, not causal benefit of capital'),
      ('Revenue/customer growth','Repeated dated measures for each company','No adequate comparable panel in acquired sources','Collect a company-month panel'),
      ('Startup survival','Event date, as-of features, observation end, entity ID','Spain fixed endpoint; CB dates imperfect; YC lacks event dates','No deployable general model demonstrated'),
      ('Company valuation','Validated round valuation with stage/market/date','31 positive pre-money and 1,194 positive post-money in CB2013','Insufficient for a general valuation service'),
      ('Sector evidence','Cited, dated, verified examples and documents','YC descriptions, historical CB records, checked IdeaProof events','RAG evidence; do not use corpus frequency as population risk')]
    pd.DataFrame(feature_map,columns=['capability','required_fields','observed_coverage','decision']).to_csv(TABLE/'feature_availability_and_use.csv',index=False)
    intro=[
      'التوصية: نبني الـsimulation الأساسي على التدفقات النقدية ومدخلات المستخدم، ونستخدم WDI للسياق الاقتصادي وRAG للأدلة. بولندا تصلح لتجربة ML مالية منفصلة بشروط. بقية المصادر تدعم البحث والمقارنات أو تجارب تاريخية، ولا توجد بينها داتا أثبتت صلاحية تقدير احتمال فشل ستارتاب مصرية بعد تغيير قرار.',
      'العشرة المقصودين هم التسعة في handout السابق ومعاهم Startup Success الموجود محليًا. بولندا مصدر واحد بخمسة ملفات مختلفة الأفق. راجعنا النسخ المحلية، بما فيها الملفات الخام المضغوطة والجداول المرتبطة، ولم نجمع صفوف مصادر متداخلة أو نحدّثها بصمت.',
      'نفصل بين ثلاثة أشياء: حساب ماذا يحدث للنقد تحت افتراضات محددة؛ تغير درجة موديل عند تغيير مدخلات متسقة؛ وإثبات أن القرار نفسه يسبب تحسن البقاء أو النمو. أول شيء ممكن بدون dataset تدريب. الثاني يحتاج موديل صالح لنطاقه. الثالث يحتاج تصميمًا سببيًا وبيانات مقارنة غير موجودة هنا.',
      'التحليل يشمل التغطية والأعمدة، النقص والأصفار، توازن النتائج، التكرار داخل الملفات وعبر المصادر، ترتيب التواريخ، مصدر labels، الارتباطات، قابلية توفير المدخلات وقت القرار، الوحدات، واختبارات ML حيث الهدف قابل للتعريف. لم ندرّب نموذج فشل على بيانات لا تحتوي ناجين أو تاريخ نتيجة صالحًا.']
    methods=[
      'لـPoland وTaiwan: Logistic Regression وHistGradientBoosting بإعدادات ثابتة، 5-fold validation، seed42. كل التعويض والـscaling داخل training fold. المتجهات المالية المتطابقة بقيت معًا؛ هوية الشركة الحقيقية غير متاحة. لا SMOTE، ولا بحث hyperparameters، ولا اختيار threshold لتحسين الاختبار.',
      'لـStartup Success: الفئة الموجبة في التجربة هي closed، بعكس عمود labels الأصلي. جمعنا التكرار حسب معرّف الشركة. النتائج تعني الفصل داخل عينة acquired/closed؛ لا تعد تقييمًا صالحًا لفشل شركات عاملة جديدة.',
      'لـCrunchbase: اختبار زمني على حدث تمويل تالٍ مسجّل، مع فصل الشركات وفجوة2010. لا يُسمّى real-time backtest لأن المعلومات تاريخية أُضيفت بأثر رجعي وتغطية عدم الحدث غير مؤكدة.',
      'AUC تقيس ترتيب الحالات، وAP تقيس جودة ترتيب الفئة النادرة وتُقرأ بجانب نسبتها. أرقام المصادر المختلفة ليست leaderboard واحدًا لأن الـtargets والعينات مختلفة. threshold=0.5 ثابت، والاحتمالات غير معايرة لسوق مصر. اختلاف الأداء بين feature sets لا يثبت تأثيرًا سببيًا لأي feature.',
      'إسبانيا تستخدم نتائج التجربة السابقة الموثقة، ب10تكرارات، ولم نعد تدريبها لمجرد المقارنة. بقية الاختبارات الجديدة لها تقسيم ثابت واحد؛ ليست نتيجة نهائية أو أفضل أداء ممكن. لم ننفذ تدريبًا سببيًا أو معايرة خارجية أو استقصاءً يدويًا لكل شركة.']
    body='<header><p>Egyptian Startup Intelligence System · 23 October 2026</p><h1>مراجعة الداتا المتاحة للـML والـsimulation</h1></header>'
    body+=''.join(f'<p>{html.escape(x)}</p>' for x in intro)
    body+='<nav>'+''.join(f'<a href="#{s["key"]}">{html.escape(s["title"])}</a>' for s in sections)+'</nav>'
    body+='<h2 id="decision">قرار استخدام كل مصدر</h2><div class="scroll">'+pd.DataFrame(decisions)[['dataset','decision']].to_html(index=False,border=0)+'</div>'
    body+='<h2 id="method">طريقة التقييم وحدود الاختبارات</h2>'+''.join(f'<p>{html.escape(x)}</p>' for x in methods)
    body+=pic('benchmark_comparison.png','نفس الخوارزمية على أسئلة مختلفة. ارتفاع AUC لا يحدد وحده أن المصدر مناسب للمنتج.')
    body+=table('benchmark_results.csv','كل نتائج المودلز، مع precision وrecall وBrier',None)
    for s in sections:
        body+=f'<section id="{s["key"]}"><h2>{html.escape(s["title"])}</h2><p class="question">{html.escape(s["question"])}</p><p><strong>القرار: {html.escape(s["decision"])}</strong></p>'
        body+=''.join(f'<p>{html.escape(x)}</p>' for x in s['paragraphs'])
        body+='<p>المصادر: '+', '.join(f'<a href="{SOURCES[k][1]}">{SOURCES[k][0]}</a>' for k in s['sources'])+'</p>'
        for f in s['figures']:body+=pic(f)
        for args in s['tables']:body+=table(*args)
        body+='</section>'
    body+='<h2 id="overlap">الدمج والـensemble</h2><p>مصادر Crunchbase الثلاثة وStartup Success متداخلة. الدمج الصحيح يكون سجل شركة موحدًا مع المصدر وتاريخ المعلومة، وليس تكديس الصفوف كعينات مستقلة. ممنوع اعتبار نسخة اختبارًا مستقلًا إذا كانت نفس الشركات موجودة في التدريب.</p>'
    body+=table('source_overlap.csv','تداخل روابط الشركات بين المصادر',10)
    body+='<p>Ensemble بين مودلز مختلفة لنفس الـtarget ونفس الأفق ومعايرة مشتركة ممكن يتختبر. متوسط درجة إفلاس بولندا، ودرجة acquired في Startup Success، وحالة YC ليس احتمال فشل له معنى. في النظام المقترح ندمج نتائج مهام مختلفة في الرد، ونحافظ على معنى كل نتيجة بدل دمج احتمالات غير متجانسة.</p>'
    body+='<h2 id="questions">أسئلة الـsimulation التي نستطيع تقديمها</h2><div class="scroll">'+questions.to_html(index=False,border=0)+'</div>'
    body+='<h2 id="example">مثال حسابي، وليس بيانات شركة حقيقية</h2><p>شركة افتراضية لديها مليون جنيه نقدًا، ومقبوضات شهرية200ألف ومدفوعات300ألف. صافي الاستهلاك النقدي100ألف والـrunway البسيط10شهور. تقليل المدفوعات20% مع ثبات المقبوضات يجعل الصافي40ألف، فيصبح25شهرًا. هذا حساب تحت افتراضات، ولا يقول إن تقليل المصروفات لن يقلل المبيعات.</p>'
    body+=table('illustrative_scenarios_NOT_observed_data.csv','السيناريوهات والأرقام والافتراضات',10)
    body+='<p>في التطبيق الفعلي نستخدم cash[t+1] = cash[t] + cash_receipts[t] − cash_payments[t] + financing[t]. نفصل التمويل عن الإيراد، ونضيف الضرائب والمدفوعات الرأسمالية وأقساط الدين ضمن التدفقات المناسبة مرة واحدة. لو صافي الاستهلاك صفر أو سالب فلا نقسم عليه لإنتاج مدة سالبة؛ نعرض أن النقد لا ينفد تحت الافتراضات الحالية أو داخل الأفق المعروض. الدفع المؤجل ومواعيد التحصيل قد يغيروا يوم نفاد النقد حتى لو المتوسط الشهري ثابت.</p>'
    body+='<h2 id="work">الشغل المقترح للفريق</h2><ol><li>نثبت scope الأسئلة: runway، تمويل مطلوب، تكلفة توظيف، صدمة عملة، وتغير تكلفة دين. نحدد لكل سؤال المدخلات والافتراضات ووحدة القياس.</li><li>نجهز schema مالي موحدًا لمدخلات المستخدم: نقد متاح، إيرادات محصلة، مصروفات ثابتة ومتغيرة، أجور، دين وتوقيته، تعرض العملات، والتمويل المتوقع. لا نطلب95نسبة مبهمة.</li><li>نخصص تجربة ML واحدة لبولندا بأفق سنة أو سنتين واضح، ونراجع المدخلات القابلة للتوفير ونقصها والاتساق المحاسبي. أي فشل في توحيد الوحدات أو الاختبار الخارجي يبقي النتيجة بحثية.</li><li>نستخدم WDI كسياق تاريخي موثق، ونضيف مصادر أحدث لتوقيت السيناريو عند التنفيذ. الـRAG يشرح السياق ويستشهد بالمصادر ولا يخترع معاملات تأثير على شركة.</li><li>لو عايزين توقع نمو أو فشل حقيقي، نجمع company-month panel بموافقة الشركات: entity ID، تاريخ الملاحظة، النقد والتدفقات، التمويل، الموظفون والعملاء، تاريخ النتيجة وتعريفها، ونهاية الرصد. بيانات المعارف مفيدة لاختبار الـschema لكنها ليست عينة سوق ممثلة بمجرد جمعها.</li></ol>'
    body+='<h2>ماذا تعني النتيجة للمشروع؟</h2><p>القيمة الأقرب للتنفيذ هي محاكاة مالية واضحة مع سياق اقتصادي موثق وRAG. الـML المالي يبقى مسارًا مشروطًا بجودة المدخلات والاختبار. هذه المراجعة لم تثبت وجود dataset يسمح بوعد المستخدم بنسبة فشل مصرية أو أثر سببي لتغيير مصروفاته، ولم نحتج اختراع النسبة دي عشان يكون عندنا simulation مفيد.</p>'
    body+='<p>المراجعة محلية ولم تُرفع تلقائيًا إلى GitHub. ملفات مصدر Crunchbase وYC تظل بترخيص إعادة استخدام غير متحقق؛ فحص البيانات محليًا لا يحسم حقوق إعادة توزيعها.</p>'
    css='''body{font-family:Tahoma,Arial,sans-serif;color:#202020;background:#fff;max-width:1100px;margin:35px auto;padding:0 28px;font-size:16px;line-height:1.95}h1{font-size:29px;line-height:1.45}h2{font-size:23px;margin-top:48px;padding-top:15px;border-top:1px solid #bbb}header p,figcaption{color:#555;font-size:13px}a{color:#a51f2a;text-decoration:underline}nav{display:flex;flex-wrap:wrap;gap:8px 22px;border-block:1px solid #ddd;padding:18px 0;margin:25px 0}.question{font-size:19px;font-weight:bold}p{margin:16px 0}table{border-collapse:collapse;width:100%;font-size:13px;line-height:1.7}th,td{border:1px solid #d5d5d5;padding:9px 11px;vertical-align:top;text-align:start}th{background:#f1f1f1}tr:nth-child(even){background:#fafafa}.scroll{overflow-x:auto;margin:18px 0}details{margin:18px 0}summary{cursor:pointer;font-weight:bold}figure{margin:28px 0}img{display:block;width:100%;height:auto}li{margin:12px 0}code{direction:ltr;unicode-bidi:embed}section{scroll-margin-top:20px}@media print{body{font-size:11pt}nav{display:none}h2{break-after:avoid}img{max-height:220mm;object-fit:contain}}'''
    report=OUT/'dataset_simulation_review_ar.html';report.write_text(f'<!doctype html><html lang="ar" dir="rtl"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>مراجعة الداتا والـsimulation</title><style>{css}</style><body>{body}</body></html>',encoding='utf-8')
    save_json('review_sources',[{'name':v[0],'url':v[1],'reviewed_on':'2026-10-23'} for v in SOURCES.values()])
    # Notebook uses the same saved evidence, avoiding accidental expensive retraining.
    cells=[nbformat.v4.new_markdown_cell('# مراجعة 10 مصادر بيانات للـsimulation\n\n'+'\n\n'.join(intro))]
    def code(s):cells.append(nbformat.v4.new_code_cell(textwrap.dedent(s).strip()))
    code('''
        from pathlib import Path
        import json, hashlib
        import pandas as pd
        from IPython.display import display, Image
        ROOT = next(p for p in [Path.cwd(), *Path.cwd().parents] if (p/'reports/dataset_review/profiles.json').exists())
        OUT = ROOT/'reports/dataset_review'
        TABLE, FIG = OUT/'tables', OUT/'figures'
        profiles = json.loads((OUT/'profiles.json').read_text(encoding='utf-8'))
        for item in json.loads((OUT/'source_manifest.json').read_text(encoding='utf-8')):
            assert hashlib.sha256((ROOT/item['path']).read_bytes()).hexdigest() == item['sha256']
        pd.set_option('display.max_columns', 12)
        pd.set_option('display.max_colwidth', 95)
        def show_table(name, n=15): display(pd.read_csv(TABLE/name).head(n))
        print('Saved source checksums verified. This notebook reads audit results; it does not retrain models.')
        show_table('dataset_decisions.csv', 10)
    ''')
    cells.append(nbformat.v4.new_markdown_cell('## بروتوكول المقارنة\n\n'+'\n\n'.join(methods)))
    code("show_table('benchmark_results.csv', 40)\ndisplay(Image(filename=str(FIG/'benchmark_comparison.png')))")
    for s in sections:
        cells.append(nbformat.v4.new_markdown_cell('## '+s['title']+'\n\n**السؤال:** '+s['question']+'\n\n**القرار:** '+s['decision']+'\n\n'+'\n\n'.join(s['paragraphs'])+'\n\n'+' · '.join(f'[{SOURCES[k][0]}]({SOURCES[k][1]})' for k in s['sources'])))
        lines=[f"display(pd.Series({{k: v for k,v in profiles[{s['key']!r}].items() if k in ['rows','columns','missing_cells','missing_pct','exact_duplicate_rows','constant_columns','target','status']}}))"]
        lines += [f"show_table({args[0]!r}, {args[2] or 50})" for args in s['tables']]
        lines += [f"display(Image(filename=str(FIG/{f!r})))" for f in s['figures']]
        code('\n'.join(lines))
    cells.append(nbformat.v4.new_markdown_cell('## ربط المصادر بأسئلة المشروع\n\nالجداول التالية تفرق بين الحساب المشروط، والتنبؤ، والتفسير السببي. الأرقام في السيناريوهات أمثلة افتراضية وليست سجلات تدريب.'))
    code("show_table('simulation_questions.csv', 20)\nshow_table('feature_availability_and_use.csv', 20)\nshow_table('illustrative_scenarios_NOT_observed_data.csv', 10)\nshow_table('source_overlap.csv', 10)")
    cells.append(nbformat.v4.new_markdown_cell('## إعادة التشغيل\n\nشغّل السكريبتس الموثقة في `scripts/README.md` لإعادة إنشاء النتائج. لا نكدّس مصادر مختلفة الأهداف في dataset واحدة، ولا ننشر البيانات الخام ذات الحقوق غير المتحققة. التفاصيل الكاملة في `reports/dataset_review/dataset_simulation_review_ar.html`.'))
    notebook=nbformat.v4.new_notebook(cells=cells,metadata={'kernelspec':{'display_name':'Python 3','language':'python','name':'python3'}})
    path=ROOT/'notebooks/02_datasets_simulation_review.ipynb'
    kernel_root=ROOT/'tmp/dataset_review_jupyter';kernel=kernel_root/'kernels/dataset-review';kernel.mkdir(parents=True,exist_ok=True)
    (kernel/'kernel.json').write_text(json.dumps({'argv':[sys.executable,'-m','ipykernel_launcher','-f','{connection_file}'],'display_name':'Dataset review','language':'python','env':{'OMP_NUM_THREADS':'1','OPENBLAS_NUM_THREADS':'1'}}),encoding='utf-8')
    old=os.environ.get('JUPYTER_PATH');os.environ['JUPYTER_PATH']=str(kernel_root)+(os.pathsep+old if old else '')
    if sys.platform=='win32':
        import asyncio
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    NotebookClient(notebook,timeout=180,kernel_name='dataset-review',resources={'metadata':{'path':str(ROOT)}}).execute()
    notebook.metadata.kernelspec={'display_name':'Python 3','language':'python','name':'python3'}
    nbformat.write(notebook,path)
    script_names=['audit_all_datasets.py','benchmark_dataset_candidates.py','audit_dataset_controls.py','audit_funding_timeline.py','build_dataset_review.py']
    save_json('analysis_manifest',{'analysis_date':'2026-10-23','source_snapshot':'2026-10-08, plus verified Spain 2026-10-23','dataset_families':10,'profiled_tables':len(profiles),'original_sources_unchanged':True,'scripts':{s:hashlib.sha256((ROOT/'scripts'/s).read_bytes()).hexdigest() for s in script_names},'notebook_code_cells':sum(c.cell_type=='code' for c in notebook.cells),'notebook_errors':sum(o.output_type=='error' for c in notebook.cells if c.cell_type=='code' for o in c.outputs),'model_scope':'Exploratory evaluation; no deployed or externally calibrated model.'})
    print('Report:',report);print('Executed notebook:',path)

if __name__=='__main__':main()
