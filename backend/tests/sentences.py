"""Hand-written dictations with the card each should produce. A smoke test, not accuracy evidence."""
def T(lang, text, type, number, marks, question, answer=None, options=(), pairs=()):
    return dict(lang=lang, text=text, gold=dict(type=type, number=number, marks=marks, question=question, answer=answer, options=list(options), pairs=[tuple(p) for p in pairs]))
TESTS = [
 T("en","Question 3, two marks, what is photosynthesis? Option A making food, option B breathing, option C sleeping. Correct answer is option A.","mcq",3,2,"What is photosynthesis?","A",["making food","breathing","sleeping"]),
 T("en","Question number five for one mark, which planet is closest to the sun? Options are Venus, Mercury and Mars. The answer is Mercury.","mcq",5,1,"Which planet is closest to the sun?","B",["Venus","Mercury","Mars"]),
 T("en","Question 1, one mark, true or false, the sun rises in the west. The answer is false.","true_false",1,1,"The sun rises in the west.","False"),
 T("en","Question two, one mark, fill in the blank, the capital of France is dash. Answer is Paris.","fill_blank",2,1,"The capital of France is _____","Paris"),
 T("en","Question 9, four marks, match the following, cow with calf, dog with puppy, cat with kitten.","match",9,4,"Match the following",None,(),[("cow","calf"),("dog","puppy"),("cat","kitten")]),
 T("en","Question 6, five marks, explain in detail the causes of the First World War.","long_answer",6,5,"Explain in detail the causes of the First World War."),
 T("en","Question 7, short answer, define osmosis, for two marks.","short_answer",7,2,"Define osmosis"),
 T("en","Question 8, three marks, a student scored 40 marks out of 50, find the percentage in one sentence.","short_answer",8,3,"A student scored 40 marks out of 50, find the percentage in one sentence."),
 T("hi","प्रश्न तीन, दो अंक, प्रकाश संश्लेषण क्या है? विकल्प ए भोजन बनाना, विकल्प बी सांस लेना, विकल्प सी सोना। सही उत्तर विकल्प ए।","mcq",3,2,"प्रकाश संश्लेषण क्या है?","A",["भोजन बनाना","सांस लेना","सोना"]),
 T("hi","सवाल नंबर चार एक नंबर का भारत की राजधानी क्या है ऑप्शन ए मुंबई ऑप्शन बी दिल्ली ऑप्शन सी चेन्नई ऑप्शन डी कोलकाता सही जवाब ऑप्शन बी","mcq",4,1,"भारत की राजधानी क्या है","B",["मुंबई","दिल्ली","चेन्नई","कोलकाता"]),
 T("hi","प्रश्न एक, एक अंक, सही या गलत, सूरज पश्चिम से निकलता है। उत्तर है गलत।","true_false",1,1,"सूरज पश्चिम से निकलता है।","False"),
 T("hi","प्रश्न पाँच, एक अंक, रिक्त स्थान भरिए, भारत का राष्ट्रीय पक्षी डैश है। सही उत्तर मोर है।","fill_blank",5,1,"भारत का राष्ट्रीय पक्षी _____ है।","मोर"),
 T("hi","प्रश्न छह, तीन अंक, जोड़ी मिलाइए, गाय और बछड़ा, कुत्ता और पिल्ला, शेर और शावक।","match",6,3,"जोड़ी मिलाइए",None,(),[("गाय","बछड़ा"),("कुत्ता","पिल्ला"),("शेर","शावक")]),
 T("hi","प्रश्न सात, पांच अंक, जल चक्र को विस्तार से समझाइए।","long_answer",7,5,"जल चक्र को विस्तार से समझाइए।"),
 T("hi","प्रश्न ८, २ अंक, गुरुत्वाकर्षण की परिभाषा एक वाक्य में लिखिए।","short_answer",8,2,"गुरुत्वाकर्षण की परिभाषा एक वाक्य में लिखिए।"),
 T("hi","प्रश्न नौ, दो अंक, photosynthesis की definition संक्षेप में लिखिए।","short_answer",9,2,"photosynthesis की definition संक्षेप में लिखिए।"),
 T("mr","प्रश्न तीन, दोन गुण, प्रकाश संश्लेषण म्हणजे काय? पर्याय अ अन्न तयार करणे, पर्याय ब श्वास घेणे, पर्याय क झोपणे. योग्य उत्तर पर्याय अ.","mcq",3,2,"प्रकाश संश्लेषण म्हणजे काय?","A",["अन्न तयार करणे","श्वास घेणे","झोपणे"]),
 T("mr","प्रश्न क्रमांक चार एक गुण महाराष्ट्राची राजधानी कोणती पर्याय ए पुणे पर्याय बी मुंबई पर्याय सी नागपूर बरोबर उत्तर पर्याय बी","mcq",4,1,"महाराष्ट्राची राजधानी कोणती","B",["पुणे","मुंबई","नागपूर"]),
 T("mr","प्रश्न एक, एक गुण, चूक की बरोबर, सूर्य पश्चिमेला उगवतो. उत्तर आहे चूक.","true_false",1,1,"सूर्य पश्चिमेला उगवतो.","False"),
 T("mr","प्रश्न पाच, एक गुण, रिकाम्या जागा भरा, भारताचा राष्ट्रीय पक्षी डॅश आहे. योग्य उत्तर मोर.","fill_blank",5,1,"भारताचा राष्ट्रीय पक्षी _____ आहे.","मोर"),
 T("mr","प्रश्न सहा, तीन गुण, जोड्या लावा, गाय आणि वासरू, कुत्रा आणि पिल्लू, सिंह आणि छावा.","match",6,3,"जोड्या लावा",None,(),[("गाय","वासरू"),("कुत्रा","पिल्लू"),("सिंह","छावा")]),
 T("mr","प्रश्न सात, पाच गुण, जलचक्र सविस्तर स्पष्ट करा.","long_answer",7,5,"जलचक्र सविस्तर स्पष्ट करा."),
 T("mr","प्रश्न आठ, दोन गुणांसाठी, गुरुत्वाकर्षणाची व्याख्या एका वाक्यात लिहा.","short_answer",8,2,"गुरुत्वाकर्षणाची व्याख्या एका वाक्यात लिहा."),
 T("mr","प्रश्न दहा, दोन गुण, सजीवांची दोन लक्षणे थोडक्यात लिहा.","short_answer",10,2,"सजीवांची दोन लक्षणे थोडक्यात लिहा."),
]
