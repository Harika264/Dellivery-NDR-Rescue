from __future__ import annotations

from typing import Any

# Polite, clear, natural localized templates in en, hi, hinglish, ta
# NONE of these ever promise refunds, discounts, or free delivery.
TEMPLATES: dict[str, dict[str, str]] = {
    "greeting_unreachable": {
        "en": (
            "Hello {name}, this is Dellivery regarding your {brand} COD order (AWB {awb}, ₹{cod_amount}). "
            "Our courier could not reach you on the last attempt. "
            "Would you like us to re-attempt delivery? Please share your preferred day (today to 3 days ahead, no Sundays) and slot (morning, afternoon, or evening)."
        ),
        "hi": (
            "नमस्ते {name}, यह संदेश Dellivery की ओर से आपके {brand} COD ऑर्डर (AWB {awb}, ₹{cod_amount}) के बारे में है। "
            "पिछली बार डिलीवरी के दौरान आपसे संपर्क नहीं हो सका। "
            "क्या आप दोबारा डिलीवरी चाहते हैं? कृपया पसंदीदा दिन (आज से अगले 3 दिन, रविवार छोड़कर) और समय (सुबह, दोपहर या शाम) बताएं।"
        ),
        "hinglish": (
            "Namaste {name}, Dellivery se aapke {brand} COD order (AWB {awb}, ₹{cod_amount}) ke baare mein message hai. "
            "Pichli koshish mein courier aapse contact nahi kar paya. "
            "Kya aap re-attempt chahte hain? Kripya apna preferred din (aaj se 3 din tak, Sunday chhodkar) aur slot (subah, dopahar, ya shaam) batayein."
        ),
        "ta": (
            "வணக்கம் {name}, உங்கள் {brand} COD ஆர்டர் (AWB {awb}, ₹{cod_amount}) குறித்து Dellivery சார்பில் தொடர்பு கொள்கிறோம். "
            "கடந்த முயற்சியில் உங்களைத் தொடர்பு கொள்ள முடியவில்லை. "
            "மீண்டும் டெலிவரி செய்யலாமா? விருப்பமான நாள் (இன்று முதல் 3 நாட்களுக்குள், ஞாயிறு தவிர) மற்றும் நேரத்தை (காலை, மதியம் அல்லது மாலை) தெரிவிக்கவும்."
        ),
    },
    "greeting_address": {
        "en": (
            "Hello {name}, our courier faced an address issue delivering your {brand} COD order (AWB {awb}, ₹{cod_amount}). "
            "Could you please share the complete house/flat address, a nearby landmark, and your 6-digit pincode so we can deliver smoothly?"
        ),
        "hi": (
            "नमस्ते {name}, आपके {brand} COD ऑर्डर (AWB {awb}, ₹{cod_amount}) की डिलीवरी में पते की समस्या आई है। "
            "कृपया पूरा पता (मकान/फ्लैट नंबर), पास का लैंडमार्क और 6 अंकों का पिनकोड साझा करें।"
        ),
        "hinglish": (
            "Namaste {name}, aapke {brand} COD order (AWB {awb}, ₹{cod_amount}) ki delivery mein address issue aaya hai. "
            "Kripya apna poora address (flat/house no.), paas ka landmark aur 6-digit pincode share karein."
        ),
        "ta": (
            "வணக்கம் {name}, உங்கள் {brand} COD ஆர்டரை (AWB {awb}, ₹{cod_amount}) டெலிவரி செய்யும்போது முகவரி சிக்கல் ஏற்பட்டது. "
            "தயவுசெய்து முழு முகவரி (வீடு/ஃபிளாட் எண்), அருகிலுள்ள அடையாளம் (landmark) மற்றும் 6 இலக்க பின்கோடை பகிரவும்."
        ),
    },
    "greeting_cod": {
        "en": (
            "Hello {name}, our courier noted cash wasn't ready for your {brand} COD order (AWB {awb}, ₹{cod_amount}). "
            "Would you like to switch to online prepaid payment (we will send a secure payment link via our system), or schedule a re-attempt when cash is ready?"
        ),
        "hi": (
            "नमस्ते {name}, आपके {brand} COD ऑर्डर (AWB {awb}, ₹{cod_amount}) के लिए नकद तैयार नहीं था। "
            "क्या आप ऑनलाइन प्रीपेड भुगतान पर स्विच करना चाहते हैं, या जब नकद तैयार हो तब के लिए दोबारा डिलीवरी शेड्यूल करें?"
        ),
        "hinglish": (
            "Namaste {name}, aapke {brand} COD order (AWB {awb}, ₹{cod_amount}) ke liye cash ready nahi tha. "
            "Kya aap online prepaid payment par switch karna chahte hain (payment link bhej diya jayega), ya re-attempt schedule karein?"
        ),
        "ta": (
            "வணக்கம் {name}, உங்கள் {brand} COD ஆர்டருக்கு (AWB {awb}, ₹{cod_amount}) ரொக்கம் தயாராக இல்லை எனத் தகவல் கிடைத்தது. "
            "ஆன்லைன் ப்ரீபெய்ட் கட்டணத்திற்கு மாற்றலாமா அல்லது மீண்டும் டெலிவரி தேதி அமைக்கலாமா?"
        ),
    },
    "greeting_refused": {
        "en": (
            "Hello {name}, our courier marked your {brand} COD order (AWB {awb}, ₹{cod_amount}) as refused / not ordered. "
            "Could you confirm if you or a family member placed this order and would like a re-attempt, or should we cancel and return it to the seller?"
        ),
        "hi": (
            "नमस्ते {name}, आपके {brand} COD ऑर्डर (AWB {awb}, ₹{cod_amount}) को अस्वीकार/ऑर्डर नहीं किया गया के रूप में चिह्नित किया गया है। "
            "क्या यह ऑर्डर आपने या परिवार के किसी सदस्य ने किया था और आप डिलीवरी चाहते हैं, या हम इसे वापस (RTO) कर दें?"
        ),
        "hinglish": (
            "Namaste {name}, aapke {brand} COD order (AWB {awb}, ₹{cod_amount}) ko refused / not ordered mark kiya gaya hai. "
            "Kya yeh order aapne ya family member ne kiya tha aur aap delivery chahte hain, ya hum ise cancel karke wapas bhej dein?"
        ),
        "ta": (
            "வணக்கம் {name}, உங்கள் {brand} COD ஆர்டர் (AWB {awb}, ₹{cod_amount}) மறுக்கப்பட்டது/ஆர்டர் செய்யப்படவில்லை எனக் குறிக்கப்பட்டுள்ளது. "
            "நீங்கள் அல்லது குடும்பத்தினர் இதை ஆர்டர் செய்தீர்களா? மீண்டும் டெலிவரி செய்யலாமா அல்லது ரத்து செய்து திருப்பி அனுப்பலாமா?"
        ),
    },
    "greeting_future": {
        "en": (
            "Hello {name}, you requested a later delivery for your {brand} COD order (AWB {awb}, ₹{cod_amount}). "
            "Please share your preferred date (today to 3 days ahead, excluding Sundays) and slot (morning, afternoon, or evening)."
        ),
        "hi": (
            "नमस्ते {name}, आपने अपने {brand} COD ऑर्डर (AWB {awb}, ₹{cod_amount}) की डिलीवरी बाद में करने का अनुरोध किया था। "
            "कृपया पसंदीदा दिन (आज से 3 दिन तक, रविवार छोड़कर) और समय (सुबह, दोपहर या शाम) बताएं।"
        ),
        "hinglish": (
            "Namaste {name}, aapne apne {brand} COD order (AWB {awb}, ₹{cod_amount}) ki delivery baad mein rakhne ko kaha tha. "
            "Kripya apna preferred din (aaj se 3 din tak, Sunday chhodkar) aur slot (subah, dopahar, ya shaam) batayein."
        ),
        "ta": (
            "வணக்கம் {name}, உங்கள் {brand} COD ஆர்டரை (AWB {awb}, ₹{cod_amount}) பின்னர் டெலிவரி செய்யக் கேட்டிருந்தீர்கள். "
            "விருப்பமான நாள் (இன்று முதல் 3 நாட்களுக்குள், ஞாயிறு தவிர) மற்றும் நேரத்தை (காலை, மதியம் அல்லது மாலை) தெரிவிக்கவும்."
        ),
    },
    "opt_out": {
        "en": "You have been opted out. We will not send any more messages for this shipment.",
        "hi": "आपको ऑप्ट-आउट कर दिया गया है। अब इस शिपमेंट के लिए आपको कोई और संदेश नहीं भेजा जाएगा।",
        "hinglish": "Aapko opt-out kar diya gaya hai. Ab is shipment ke liye koi aur message nahi bheja jayega.",
        "ta": "உங்களுக்கு இனி இந்த ஆர்டர் குறித்த செய்திகள் அனுப்பப்படாது. உங்கள் விருப்பம் பதிவு செய்யப்பட்டது.",
    },
    "close_politely": {
        "en": "We are sorry for the inconvenience and will end this chat politely now. If you need assistance, please contact our support team at {ops_contact}.",
        "hi": "असुविधा के लिए हमें खेद है, हम इस चैट को यहीं विनम्रतापूर्वक समाप्त कर रहे हैं। किसी भी सहायता के लिए कृपया हमारी सपोर्ट टीम से {ops_contact} पर संपर्क करें।",
        "hinglish": "Asuvidha ke liye maafi chahte hain, hum yeh chat yahin politely band kar rahe hain. Madad ke liye kripya {ops_contact} par hamari support team se contact karein.",
        "ta": "சிரமத்திற்கு வருந்துகிறோம், இந்த உரையாடலை மரியாதையுடன் இத்துடன் முடிக்கிறோம். உதவிக்கு எங்கள் குழுவை {ops_contact} இல் தொடர்பு கொள்ளலாம்.",
    },
    "no_promise": {
        "en": "I understand, however I cannot promise any discount, refund, or free delivery. I can help schedule a re-attempt, switch to prepaid, or initiate a return (RTO) if you prefer. How would you like to proceed?",
        "hi": "मैं समझता हूँ, लेकिन मैं किसी छूट, रिफंड या मुफ़्त डिलीवरी का वादा नहीं कर सकता। मैं दोबारा डिलीवरी शेड्यूल करने, ऑनलाइन भुगतान या ऑर्डर वापस (RTO) करने में मदद कर सकता हूँ। आप क्या चाहेंगे?",
        "hinglish": "Main samajhta hoon, lekin main koi discount, refund ya free delivery promise nahi kar sakta. Main re-attempt schedule karne, prepaid switch, ya order return (RTO) mein madad kar sakta hoon. Aap kaise aage badhna chahte hain?",
        "ta": "புரிகிறது, ஆனால் தள்ளுபடி, பணம் திரும்பப் பெறுதல் அல்லது இலவச டெலிவரி ஆகியவற்றை என்னால் உறுதியளிக்க முடியாது. மீண்டும் டெலிவரி, ஆன்லைன் கட்டணம் அல்லது ஆர்டர் திரும்ப அனுப்புவதில் (RTO) உதவ முடியும். எவ்வாறு தொடர விரும்புகிறீர்கள்?",
    },
    "redirect": {
        "en": "I can only assist with your {brand} delivery (AWB {awb}). Could you please share how you would like to proceed with your order (re-attempt slot, address update, prepaid payment, or return)?",
        "hi": "मैं केवल आपके {brand} ऑर्डर (AWB {awb}) की डिलीवरी में मदद कर सकता हूँ। कृपया बताएं कि आप इस डिलीवरी के लिए क्या करना चाहते हैं (दोबारा डिलीवरी, पता सुधार, ऑनलाइन भुगतान, या वापसी)?",
        "hinglish": "Main sirf aapke {brand} order (AWB {awb}) ki delivery mein madad kar sakta hoon. Kripya batayein ki aap re-attempt, address update, prepaid payment, ya return mein se kya chahte hain?",
        "ta": "உங்கள் {brand} ஆர்டர் (AWB {awb}) டெலிவரிக்கு மட்டுமே என்னால் உதவ முடியும். மீண்டும் டெலிவரி, முகவரி திருத்தம், ஆன்லைன் கட்டணம் அல்லது ரத்து — இதில் எது வேண்டும் என்பதைத் தெரிவிக்கவும்.",
    },
    "reminder": {
        "en": "Gentle reminder regarding your {brand} COD order (AWB {awb}): please reply with your preferred delivery slot, corrected address, or whether you want to cancel. If we don't hear back, our operations team will review this shipment.",
        "hi": "आपके {brand} COD ऑर्डर (AWB {awb}) के लिए एक छोटा रिमाइंडर: कृपया अपना पसंदीदा डिलीवरी समय, सही पता या रद्दीकरण की जानकारी साझा करें। उत्तर न मिलने पर हमारी टीम इस शिपमेंट को देखेगी।",
        "hinglish": "Aapke {brand} COD order (AWB {awb}) ke liye ek chhota reminder: kripya apna preferred slot, sahi address ya cancel confirm karein. Reply na aane par hamari ops team ise handle karegi.",
        "ta": "உங்கள் {brand} COD ஆர்டர் (AWB {awb}) குறித்த நினைவூட்டல்: விருப்பமான டெலிவரி நேரம், சரியான முகவரி அல்லது ரத்து முடிவைப் பகிரவும். பதில் இல்லை எனில் எங்கள் குழு இதைத் தொடரும்.",
    },
    "confirm_reattempt": {
        "en": "Please confirm: schedule re-attempt for AWB {awb} on {date_str} ({slot}). Reply 'Yes' to confirm or share a different preference.",
        "hi": "कृपया पुष्टि करें: AWB {awb} की दोबारा डिलीवरी {date_str} ({slot}) को शेड्यूल की जाए? पुष्टि के लिए 'हाँ' लिखें या कोई अन्य समय बताएं।",
        "hinglish": "Kripya confirm karein: AWB {awb} ki re-attempt delivery {date_str} ({slot}) ko schedule karein? Confirm karne ke liye 'Haan' likhein ya koi aur slot batayein.",
        "ta": "உறுதி செய்யவும்: AWB {awb} மீண்டும் டெலிவரி {date_str} ({slot}) அன்று அமைக்கலாமா? உறுதிப்படுத்த 'ஆம்' என்று அனுப்பவும்.",
    },
    "confirm_address": {
        "en": "Please confirm your updated address for AWB {awb}: {line1}, Landmark: {landmark}, Pincode: {pincode}. Reply 'Yes' to confirm.",
        "hi": "कृपया AWB {awb} का नया पता पुष्टि करें: {line1}, लैंडमार्क: {landmark}, पिनकोड: {pincode}। पुष्टि के लिए 'हाँ' लिखें।",
        "hinglish": "Kripya AWB {awb} ka naya address confirm karein: {line1}, Landmark: {landmark}, Pincode: {pincode}. Confirm karne ke liye 'Haan' likhein.",
        "ta": "AWB {awb} புதிய முகவரியை உறுதி செய்யவும்: {line1}, அடையாளம்: {landmark}, பின்கோடு: {pincode}. உறுதிப்படுத்த 'ஆம்' என்று அனுப்பவும்.",
    },
    "confirm_prepaid": {
        "en": "Please confirm: switch AWB {awb} (₹{cod_amount}) from COD to online prepaid payment? Our system will send you the payment link. Reply 'Yes' to confirm.",
        "hi": "कृपया पुष्टि करें: क्या AWB {awb} (₹{cod_amount}) को COD से ऑनलाइन प्रीपेड भुगतान में बदला जाए? हमारा सिस्टम आपको भुगतान लिंक भेजेगा। पुष्टि के लिए 'हाँ' लिखें।",
        "hinglish": "Kripya confirm karein: AWB {awb} (₹{cod_amount}) ko COD se online prepaid mein switch karein? Payment link system se bhej diya jayega. Confirm karne ke liye 'Haan' likhein.",
        "ta": "உறுதி செய்யவும்: AWB {awb} (₹{cod_amount}) COD-இல் இருந்து ஆன்லைன் ப்ரீபெய்டுக்கு மாற்றலாமா? கட்டண இணைப்பு அனுப்பப்படும். உறுதிப்படுத்த 'ஆம்' என்று அனுப்பவும்.",
    },
    "confirm_rto": {
        "en": "Just to confirm — should we cancel and return AWB {awb} back to {brand} (RTO)? If you or a family member did order it, we can still re-attempt instead. Reply 'Yes' to confirm return.",
        "hi": "कृपया पुष्टि करें — क्या हम AWB {awb} को रद्द करके {brand} को वापस (RTO) कर दें? यदि आपने या परिवार के किसी सदस्य ने ऑर्डर किया था, तो हम दोबारा डिलीवरी भी कर सकते हैं। वापसी के लिए 'हाँ' लिखें।",
        "hinglish": "Confirm karne ke liye — kya hum AWB {awb} cancel karke {brand} ko return (RTO) kar dein? Agar aapne ya family ne order kiya tha, toh hum re-attempt kar sakte hain. Return ke liye 'Haan' likhein.",
        "ta": "உறுதி செய்யவும் — AWB {awb} ரத்து செய்து {brand}க்கு திருப்பி (RTO) அனுப்பலாமா? நீங்கள் அல்லது குடும்பத்தினர் ஆர்டர் செய்திருந்தால் மீண்டும் டெலிவரி செய்யலாம். ரத்து செய்ய 'ஆம்' என அனுப்பவும்.",
    },
    "done_reattempt": {
        "en": "Done! Your delivery for AWB {awb} is rescheduled for {date_str} ({slot}). Thank you for responding!",
        "hi": "हो गया! आपके AWB {awb} की डिलीवरी {date_str} ({slot}) के लिए फिर से शेड्यूल कर दी गई है। धन्यवाद!",
        "hinglish": "Ho gaya! Aapke AWB {awb} ki delivery {date_str} ({slot}) ke liye reschedule kar di gayi hai. Dhanyavaad!",
        "ta": "முடிந்தது! உங்கள் AWB {awb} டெலிவரி {date_str} ({slot}) அன்று மீண்டும் திட்டமிடப்பட்டுள்ளது. நன்றி!",
    },
    "done_address": {
        "en": "Done! Your updated address (Pincode {pincode}, Landmark: {landmark}) has been saved in our delivery system for AWB {awb}. Thank you!",
        "hi": "हो गया! आपका नया पता (पिनकोड {pincode}, लैंडमार्क: {landmark}) AWB {awb} के लिए अपडेट कर दिया गया है। धन्यवाद!",
        "hinglish": "Ho gaya! Aapka naya address (Pincode {pincode}, Landmark: {landmark}) AWB {awb} ke liye update kar diya gaya hai. Dhanyavaad!",
        "ta": "முடிந்தது! உங்கள் புதிய முகவரி (பின்கோடு {pincode}, அடையாளம்: {landmark}) AWB {awb}க்கு புதுப்பிக்கப்பட்டது. நன்றி!",
    },
    "done_prepaid": {
        "en": "Done! AWB {awb} has been switched to prepaid. Our system will send you the online payment link shortly. Thank you!",
        "hi": "हो गया! AWB {awb} को प्रीपेड में बदल दिया गया है। हमारा सिस्टम जल्द ही भुगतान लिंक भेजेगा। धन्यवाद!",
        "hinglish": "Ho gaya! AWB {awb} ko prepaid mein switch kar diya gaya hai. Payment link jaldi hi bhej diya jayega. Dhanyavaad!",
        "ta": "முடிந்தது! AWB {awb} ப்ரீபெய்ட் கட்டணத்திற்கு மாற்றப்பட்டது. கட்டண இணைப்பு விரைவில் அனுப்பப்படும். நன்றி!",
    },
    "done_rto": {
        "en": "Understood. We have marked AWB {awb} for return to origin (RTO) as requested. Thank you for letting us know.",
        "hi": "समझ गए। आपके अनुरोध पर AWB {awb} को वापसी (RTO) के लिए चिह्नित कर दिया गया है। जानकारी देने के लिए धन्यवाद।",
        "hinglish": "Samajh gaye. Aapki request par AWB {awb} ko return (RTO) ke liye mark kar diya gaya hai. Dhanyavaad.",
        "ta": "புரிந்தது. உங்கள் வேண்டுகோளின்படி AWB {awb} திருப்பி அனுப்ப (RTO) குறிக்கப்பட்டுள்ளது. நன்றி.",
    },
    "invalid_pincode": {
        "en": "The pincode '{pincode}' appears invalid or is not serviceable by our courier partner. Please share a valid, serviceable 6-digit pincode.",
        "hi": "पिनकोड '{pincode}' अमान्य है या हमारे कूरियर पार्टनर द्वारा सेवा योग्य नहीं है। कृपया एक सही 6 अंकों का पिनकोड साझा करें।",
        "hinglish": "Pincode '{pincode}' galat hai ya hamare courier partner se serviceable nahi hai. Kripya ek valid 6-digit pincode batayein.",
        "ta": "பின்கோடு '{pincode}' தவறானது அல்லது எங்கள் கூரியர் சேவையில் இல்லை. தயவுசெய்து சரியான 6 இலக்க பின்கோடை அனுப்பவும்.",
    },
    "ask_missing_address": {
        "en": "Thanks! To update the address accurately, could you also share: {missing}?",
        "hi": "धन्यवाद! पता सही से अपडेट करने के लिए कृपया यह भी साझा करें: {missing}।",
        "hinglish": "Thanks! Address sahi update karne ke liye kripya yeh bhi share karein: {missing}.",
        "ta": "நன்றி! முகவரியைச் சரியாகப் புதுப்பிக்க தயவுசெய்து இதையும் பகிரவும்: {missing}.",
    },
    "sunday_invalid": {
        "en": "Deliveries are not available on Sundays. Please pick another day between today and 3 days ahead ({valid_dates}), and your preferred slot (morning, afternoon, or evening).",
        "hi": "रविवार को डिलीवरी उपलब्ध नहीं है। कृपया आज से 3 दिनों के बीच कोई अन्य दिन ({valid_dates}) और समय (सुबह, दोपहर या शाम) चुनें।",
        "hinglish": "Sunday ko delivery available nahi hai. Kripya koi aur din chunein ({valid_dates}) aur apna slot (subah, dopahar, ya shaam) batayein.",
        "ta": "ஞாயிற்றுக்கிழமைகளில் டெலிவரி இல்லை. தயவுசெய்து வேறு நாளை ({valid_dates}) மற்றும் நேரத்தை (காலை, மதியம் அல்லது மாலை) தேர்வு செய்யவும்.",
    },
    "ask_slot_or_date": {
        "en": "Got it! Please share your preferred date ({valid_dates}) and delivery slot (morning, afternoon, or evening).",
        "hi": "कृपया अपनी पसंदीदा तारीख ({valid_dates}) और समय (सुबह, दोपहर या शाम) साझा करें।",
        "hinglish": "Kripya apni preferred date ({valid_dates}) aur slot (subah, dopahar, ya shaam) share karein.",
        "ta": "தயவுசெய்து விருப்பமான தேதி ({valid_dates}) மற்றும் நேரத்தை (காலை, மதியம் அல்லது மாலை) தெரிவிக்கவும்.",
    },
    "slot_unavailable": {
        "en": "That time is not available for this order. Please choose from: {slots}.",
        "hi": "इस ऑर्डर के लिए वह समय उपलब्ध नहीं है। कृपया इनमें से चुनें: {slots}।",
        "hinglish": "Is order ke liye woh slot available nahi hai. Kripya inmein se chunein: {slots}.",
        "ta": "இந்த ஆர்டருக்கு அந்த நேரம் கிடைக்கவில்லை. இவற்றில் ஒன்றைத் தேர்வு செய்யவும்: {slots}.",
    },
    "team_will_help": {
        "en": "Our delivery team will take this up and help you.",
        "hi": "हमारी डिलीवरी टीम इसे देखेगी और आपकी मदद करेगी।",
        "hinglish": "Hamari delivery team ise dekhegi aur aapki madad karegi.",
        "ta": "எங்கள் டெலிவரி குழு இதைக் கவனித்து உங்களுக்கு உதவும்.",
    },
    "tms_error": {
        "en": "We saved your request, but the courier system is temporarily busy. Our operations team has been notified and will complete the update shortly.",
        "hi": "हमने आपका अनुरोध सहेज लिया है, लेकिन कूरियर सिस्टम अभी व्यस्त है। हमारी टीम को सूचित कर दिया गया है और वे इसे जल्द पूरा कर देंगे।",
        "hinglish": "Humne aapki request save kar li hai, lekin courier system abhi busy hai. Hamari ops team isse jaldi update kar degi.",
        "ta": "உங்கள் வேண்டுகோள் சேமிக்கப்பட்டது, ஆனால் கூரியர் அமைப்பு தற்போது பிஸியாக உள்ளது. எங்கள் குழு விரைவில் இதை முடித்துவிடும்.",
    },
    "cancelled_pending": {
        "en": "No problem, I have not made that change. Please tell me how you'd like to proceed with your delivery (new slot, corrected address, prepaid, or return).",
        "hi": "कोई बात नहीं, मैंने वह बदलाव नहीं किया है। कृपया बताएं कि आप डिलीवरी के लिए क्या करना चाहते हैं (नया समय, सही पता, प्रीपेड या वापसी)।",
        "hinglish": "Koi baat nahi, maine woh change nahi kiya. Kripya batayein aap kaise aage badhna chahte hain (naya slot, sahi address, prepaid, ya return).",
        "ta": "பரவாயில்லை, அந்த மாற்றம் செய்யப்படவில்லை. மீண்டும் டெலிவரி, முகவரி திருத்தம், ஆன்லைன் கட்டணம் அல்லது ரத்து — எது வேண்டும் எனத் தெரிவிக்கவும்.",
    },
}


def get_template(key: str, lang: str = "en", **kwargs: Any) -> str:
    bucket = TEMPLATES.get(key) or TEMPLATES["redirect"]
    text = bucket.get(lang) or bucket.get("en") or ""
    return text.format(**kwargs)


def greeting_key_for_reason(reason_code: str) -> str:
    mapping = {
        "CUSTOMER_NOT_REACHABLE": "greeting_unreachable",
        "ADDRESS_ISSUE": "greeting_address",
        "COD_NOT_READY": "greeting_cod",
        "CUSTOMER_REFUSED": "greeting_refused",
        "FUTURE_DELIVERY_REQUESTED": "greeting_future",
    }
    return mapping.get((reason_code or "").upper(), "greeting_unreachable")
