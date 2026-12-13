/* Hindi and Kannada for the demo app.
   How it works: screens are written in English; after each render, visible text and placeholders
   that match an entry below are swapped for the chosen language. Names, amounts and AI answers stay
   as they are. To add a string, add the English text as the key. */

const LANGS = { en: 'English', hi: 'हिंदी', kn: 'ಕನ್ನಡ' };

const T = {
  // navigation
  'Home': ['होम', 'ಮುಖಪುಟ'], 'Classes': ['क्लासें', 'ತರಗತಿಗಳು'], 'Payments': ['भुगतान', 'ಪಾವತಿಗಳು'], 'Ask': ['पूछें', 'ಕೇಳಿ'],
  'Updates': ['अपडेट', 'ಅಪ್‌ಡೇಟ್‌ಗಳು'], 'Batches': ['बैच', 'ಬ್ಯಾಚ್‌ಗಳು'], 'Attendance': ['हाज़िरी', 'ಹಾಜರಾತಿ'], 'Society': ['सोसाइटी', 'ಸೊಸೈಟಿ'],
  'Coaches': ['कोच', 'ತರಬೇತುದಾರರು'], 'Residents': ['निवासी', 'ನಿವಾಸಿಗಳು'], 'Activities': ['गतिविधियाँ', 'ಚಟುವಟಿಕೆಗಳು'],
  // login & sign-up
  'Every class, payment and milestone in your society': ['आपकी सोसाइटी की हर क्लास, हर भुगतान, हर उपलब्धि', 'ನಿಮ್ಮ ಸೊಸೈಟಿಯ ಪ್ರತಿ ತರಗತಿ, ಪಾವತಿ ಮತ್ತು ಸಾಧನೆ'],
  'For parents, coaches and trainers in apartment communities.': ['अपार्टमेंट सोसाइटी के माता-पिता, कोच और ट्रेनरों के लिए।', 'ಅಪಾರ್ಟ್‌ಮೆಂಟ್ ಸೊಸೈಟಿಗಳ ಪೋಷಕರು, ತರಬೇತುದಾರರಿಗಾಗಿ.'],
  'How are you using Activity Hub?': ['आप Activity Hub का उपयोग कैसे करेंगे?', 'ನೀವು Activity Hub ಅನ್ನು ಹೇಗೆ ಬಳಸುತ್ತೀರಿ?'],
  "I'm a parent": ['मैं माता-पिता हूँ', 'ನಾನು ಪೋಷಕ'], "I'm a coach / trainer": ['मैं कोच / ट्रेनर हूँ', 'ನಾನು ತರಬೇತುದಾರ'],
  'Track classes, attendance, progress and fees for your children.': ['बच्चों की क्लास, हाज़िरी, प्रगति और फ़ीस देखें।', 'ಮಕ್ಕಳ ತರಗತಿ, ಹಾಜರಾತಿ, ಪ್ರಗತಿ ಮತ್ತು ಶುಲ್ಕ ನೋಡಿ.'],
  'Run batches, one-tap attendance, payments and parent updates.': ['बैच चलाएँ, एक टैप में हाज़िरी, भुगतान और अभिभावकों को अपडेट।', 'ಬ್ಯಾಚ್, ಒಂದೇ ಟ್ಯಾಪ್ ಹಾಜರಾತಿ, ಪಾವತಿ ಮತ್ತು ಪೋಷಕರಿಗೆ ಮಾಹಿತಿ.'],
  'Society admin? Sign in here': ['सोसाइटी एडमिन? यहाँ साइन इन करें', 'ಸೊಸೈಟಿ ಅಡ್ಮಿನ್? ಇಲ್ಲಿ ಸೈನ್ ಇನ್ ಮಾಡಿ'],
  'Sign in as a parent': ['माता-पिता के रूप में साइन इन करें', 'ಪೋಷಕರಾಗಿ ಸೈನ್ ಇನ್ ಮಾಡಿ'],
  'Sign in as a coach / trainer': ['कोच के रूप में साइन इन करें', 'ತರಬೇತುದಾರರಾಗಿ ಸೈನ್ ಇನ್ ಮಾಡಿ'],
  'Sign in as a society admin': ['सोसाइटी एडमिन के रूप में साइन इन करें', 'ಸೊಸೈಟಿ ಅಡ್ಮಿನ್ ಆಗಿ ಸೈನ್ ಇನ್ ಮಾಡಿ'],
  'Email': ['ईमेल', 'ಇಮೇಲ್'], 'Password': ['पासवर्ड', 'ಪಾಸ್‌ವರ್ಡ್'], 'Sign in': ['साइन इन', 'ಸೈನ್ ಇನ್'], 'Sign out': ['साइन आउट', 'ಸೈನ್ ಔಟ್'],
  'New here? Create an account': ['नए हैं? अकाउंट बनाएँ', 'ಹೊಸಬರೇ? ಖಾತೆ ತೆರೆಯಿರಿ'], 'Create account': ['अकाउंट बनाएँ', 'ಖಾತೆ ತೆರೆಯಿರಿ'],
  'Back to sign in': ['साइन इन पर वापस', 'ಸೈನ್ ಇನ್‌ಗೆ ಹಿಂತಿರುಗಿ'], 'Your city': ['आपका शहर', 'ನಿಮ್ಮ ನಗರ'], 'Your society': ['आपकी सोसाइटी', 'ನಿಮ್ಮ ಸೊಸೈಟಿ'],
  'Full name': ['पूरा नाम', 'ಪೂರ್ಣ ಹೆಸರು'], 'Mobile': ['मोबाइल', 'ಮೊಬೈಲ್'], 'Name': ['नाम', 'ಹೆಸರು'],
  'Send me class and fee reminders on WhatsApp': ['क्लास और फ़ीस के रिमाइंडर WhatsApp पर भेजें', 'ತರಗತಿ ಮತ್ತು ಶುಲ್ಕದ ನೆನಪನ್ನು WhatsApp‌ನಲ್ಲಿ ಕಳುಹಿಸಿ'],
  'Create your parent account': ['माता-पिता का अकाउंट बनाएँ', 'ಪೋಷಕರ ಖಾತೆ ತೆರೆಯಿರಿ'], 'Create your coach / trainer account': ['कोच का अकाउंट बनाएँ', 'ತರಬೇತುದಾರರ ಖಾತೆ ತೆರೆಯಿರಿ'],
  'Society where you will run classes': ['जिस सोसाइटी में आप क्लास लेंगे', 'ನೀವು ತರಗತಿ ನಡೆಸುವ ಸೊಸೈಟಿ'],
  'Academy or business name': ['अकादमी या व्यवसाय का नाम', 'ಅಕಾಡೆಮಿ ಅಥವಾ ವ್ಯವಹಾರದ ಹೆಸರು'],
  // parent home
  'Family snapshot': ['परिवार का सारांश', 'ಕುಟುಂಬದ ಸಾರಾಂಶ'], 'All': ['सभी', 'ಎಲ್ಲ'], 'Add child': ['बच्चा जोड़ें', 'ಮಗುವನ್ನು ಸೇರಿಸಿ'],
  'Classes attended this month': ['इस महीने अटेंड की गई क्लासें', 'ಈ ತಿಂಗಳು ಹಾಜರಾದ ತರಗತಿಗಳು'], 'Classes remaining': ['बची हुई क्लासें', 'ಉಳಿದ ತರಗತಿಗಳು'],
  'Pending payments': ['बकाया भुगतान', 'ಬಾಕಿ ಪಾವತಿಗಳು'], 'Classes in the next 7 days': ['अगले 7 दिनों की क्लासें', 'ಮುಂದಿನ 7 ದಿನಗಳ ತರಗತಿಗಳು'],
  'Next payment due': ['अगला भुगतान', 'ಮುಂದಿನ ಪಾವತಿ'], 'Pay by UPI': ['UPI से भुगतान करें', 'UPI ಮೂಲಕ ಪಾವತಿಸಿ'], 'Upload proof': ['रसीद अपलोड करें', 'ಪುರಾವೆ ಅಪ್‌ಲೋಡ್ ಮಾಡಿ'],
  '+ Find classes': ['+ क्लास खोजें', '+ ತರಗತಿ ಹುಡುಕಿ'], 'Find classes': ['क्लास खोजें', 'ತರಗತಿ ಹುಡುಕಿ'], 'See all ›': ['सभी देखें ›', 'ಎಲ್ಲ ನೋಡಿ ›'],
  'Coming up': ['आने वाली क्लासें', 'ಮುಂಬರುವ ತರಗತಿಗಳು'], 'Full schedule ›': ['पूरा शेड्यूल ›', 'ಪೂರ್ಣ ವೇಳಾಪಟ್ಟಿ ›'], 'From coaches': ['कोच की ओर से', 'ತರಬೇತುದಾರರಿಂದ'],
  'Package': ['पैकेज', 'ಪ್ಯಾಕೇಜ್'], 'Monthly': ['मासिक', 'ಮಾಸಿಕ'], 'Call': ['कॉल', 'ಕರೆ'], 'Rate': ['रेटिंग दें', 'ರೇಟ್ ಮಾಡಿ'], 'History ›': ['इतिहास ›', 'ಇತಿಹಾಸ ›'],
  'Trial requested': ['ट्रायल का अनुरोध', 'ಟ್ರಯಲ್ ವಿನಂತಿ'],
  "Child can't make it? Open the schedule and tap “Won't attend”.": ['बच्चा नहीं आ पाएगा? शेड्यूल खोलें और “नहीं आएगा” दबाएँ।', 'ಮಗು ಬರಲಾಗದೇ? ವೇಳಾಪಟ್ಟಿ ತೆರೆದು “ಬರುವುದಿಲ್ಲ” ಒತ್ತಿ.'],
  // classes
  'Book a free trial': ['मुफ़्त ट्रायल बुक करें', 'ಉಚಿತ ಟ್ರಯಲ್ ಬುಕ್ ಮಾಡಿ'], 'per month': ['प्रति माह', 'ಪ್ರತಿ ತಿಂಗಳು'], 'No ratings yet': ['अभी कोई रेटिंग नहीं', 'ಇನ್ನೂ ರೇಟಿಂಗ್ ಇಲ್ಲ'],
  'Choose your society': ['अपनी सोसाइटी चुनें', 'ನಿಮ್ಮ ಸೊಸೈಟಿ ಆಯ್ಕೆಮಾಡಿ'], 'Select': ['चुनें', 'ಆಯ್ಕೆ'], 'Selected': ['चुनी गई', 'ಆಯ್ಕೆಯಾಗಿದೆ'], 'Join': ['जुड़ें', 'ಸೇರಿ'],
  'Who is it for?': ['यह किसके लिए है?', 'ಇದು ಯಾರಿಗಾಗಿ?'], 'Add another child': ['और बच्चा जोड़ें', 'ಇನ್ನೊಂದು ಮಗು ಸೇರಿಸಿ'],
  // schedule & absence
  'Class schedule': ['क्लास शेड्यूल', 'ತರಗತಿ ವೇಳಾಪಟ್ಟಿ'], 'Next 14 days': ['अगले 14 दिन', 'ಮುಂದಿನ 14 ದಿನಗಳು'], 'Everyone': ['सभी', 'ಎಲ್ಲರೂ'],
  "Won't attend": ['नहीं आएगा', 'ಬರುವುದಿಲ್ಲ'], 'Coach informed': ['कोच को बता दिया', 'ತರಬೇತುದಾರರಿಗೆ ತಿಳಿಸಲಾಗಿದೆ'], 'Undo': ['वापस लें', 'ರದ್ದುಮಾಡಿ'],
  'Tell the coach': ['कोच को बताएँ', 'ತರಬೇತುದಾರರಿಗೆ ತಿಳಿಸಿ'], 'Unwell': ['तबीयत ठीक नहीं', 'ಅನಾರೋಗ್ಯ'], 'Travelling': ['यात्रा पर', 'ಪ್ರಯಾಣದಲ್ಲಿ'],
  'School event': ['स्कूल का कार्यक्रम', 'ಶಾಲಾ ಕಾರ್ಯಕ್ರಮ'], 'Exams': ['परीक्षा', 'ಪರೀಕ್ಷೆ'], 'Reason (optional)': ['कारण (वैकल्पिक)', 'ಕಾರಣ (ಐಚ್ಛಿಕ)'],
  'The coach is notified. Informed absences are not counted against your package.': ['कोच को सूचना जाएगी। बताकर छुट्टी लेने पर पैकेज से क्लास नहीं कटेगी।', 'ತರಬೇತುದಾರರಿಗೆ ತಿಳಿಸಲಾಗುತ್ತದೆ. ತಿಳಿಸಿದ ಗೈರುಹಾಜರಿ ಪ್ಯಾಕೇಜ್‌ನಿಂದ ಕಡಿತವಾಗುವುದಿಲ್ಲ.'],
  // child page
  'Child profile': ['बच्चे की प्रोफ़ाइल', 'ಮಗುವಿನ ಪ್ರೊಫೈಲ್'], 'Progress': ['प्रगति', 'ಪ್ರಗತಿ'], 'Monthly summary': ['मासिक सारांश', 'ಮಾಸಿಕ ಸಾರಾಂಶ'],
  'Present': ['उपस्थित', 'ಹಾಜರು'], 'Absent': ['अनुपस्थित', 'ಗೈರು'], 'Excused': ['छुट्टी (सूचित)', 'ರಜೆ (ತಿಳಿಸಲಾಗಿದೆ)'], 'Cancelled': ['रद्द', 'ರದ್ದು'],
  'Not marked': ['दर्ज नहीं', 'ದಾಖಲಾಗಿಲ್ಲ'], 'Wrong?': ['ग़लत?', 'ತಪ್ಪೇ?'], 'AI summary': ['AI सारांश', 'AI ಸಾರಾಂಶ'], 'Classes attended': ['अटेंड की गई क्लासें', 'ಹಾಜರಾದ ತರಗತಿಗಳು'],
  'Participation': ['भागीदारी', 'ಭಾಗವಹಿಸುವಿಕೆ'], 'Missed': ['छूटीं', 'ತಪ್ಪಿದವು'], 'Paid this month': ['इस महीने भुगतान', 'ಈ ತಿಂಗಳ ಪಾವತಿ'],
  // payments
  'Fees and receipts': ['फ़ीस और रसीदें', 'ಶುಲ್ಕ ಮತ್ತು ರಸೀದಿಗಳು'], 'Paid by UPI? Upload the screenshot': ['UPI से भुगतान किया? स्क्रीनशॉट अपलोड करें', 'UPI ಮೂಲಕ ಪಾವತಿಸಿದಿರಾ? ಸ್ಕ್ರೀನ್‌ಶಾಟ್ ಅಪ್‌ಲೋಡ್ ಮಾಡಿ'],
  'AI reads the amount, UTR, date and payee and matches it to the right fee.': ['AI राशि, UTR, तारीख़ और प्राप्तकर्ता पढ़कर सही फ़ीस से मिलाता है।', 'AI ಮೊತ್ತ, UTR, ದಿನಾಂಕ ಮತ್ತು ಸ್ವೀಕರಿಸುವವರನ್ನು ಓದಿ ಸರಿಯಾದ ಶುಲ್ಕಕ್ಕೆ ಹೊಂದಿಸುತ್ತದೆ.'],
  'Choose screenshot': ['स्क्रीनशॉट चुनें', 'ಸ್ಕ್ರೀನ್‌ಶಾಟ್ ಆಯ್ಕೆಮಾಡಿ'], 'Try a sample': ['नमूना आज़माएँ', 'ಮಾದರಿ ಪ್ರಯತ್ನಿಸಿ'], 'Pending': ['बकाया', 'ಬಾಕಿ'], 'History': ['इतिहास', 'ಇತಿಹಾಸ'],
  'Pay': ['भुगतान', 'ಪಾವತಿಸಿ'], 'Due': ['देय', 'ಬಾಕಿ'], 'Overdue': ['समय निकल गया', 'ಅವಧಿ ಮೀರಿದೆ'], 'Confirmed': ['पुष्टि हो गई', 'ದೃಢಪಡಿಸಲಾಗಿದೆ'],
  'Waiting for coach': ['कोच की पुष्टि बाकी', 'ತರಬೇತುದಾರರ ದೃಢೀಕರಣ ಬಾಕಿ'], 'Nothing pending.': ['कुछ बकाया नहीं।', 'ಏನೂ ಬಾಕಿ ಇಲ್ಲ.'],
  'Open GPay / PhonePe / Paytm': ['GPay / PhonePe / Paytm खोलें', 'GPay / PhonePe / Paytm ತೆರೆಯಿರಿ'], 'Copy UPI ID': ['UPI ID कॉपी करें', 'UPI ID ನಕಲಿಸಿ'],
  "I've paid: upload screenshot": ['भुगतान कर दिया: स्क्रीनशॉट अपलोड करें', 'ಪಾವತಿಸಿದ್ದೇನೆ: ಸ್ಕ್ರೀನ್‌ಶಾಟ್ ಅಪ್‌ಲೋಡ್'],
  'Amount and UPI ID are filled in for you.': ['राशि और UPI ID पहले से भरे हैं।', 'ಮೊತ್ತ ಮತ್ತು UPI ID ಮೊದಲೇ ತುಂಬಲಾಗಿದೆ.'],
  'What the AI found': ['AI ने क्या पाया', 'AI ಕಂಡುಹಿಡಿದದ್ದು'], 'Amount': ['राशि', 'ಮೊತ್ತ'], 'Date': ['तारीख़', 'ದಿನಾಂಕ'], 'Paid to': ['किसे भुगतान', 'ಯಾರಿಗೆ ಪಾವತಿ'],
  'Done': ['हो गया', 'ಆಯಿತು'], 'Close': ['बंद करें', 'ಮುಚ್ಚಿ'], 'Payment confirmed': ['भुगतान की पुष्टि हुई', 'ಪಾವತಿ ದೃಢಪಟ್ಟಿದೆ'],
  // ask & updates
  'Ask anything': ['कुछ भी पूछें', 'ಏನಾದರೂ ಕೇಳಿ'], 'Ask about your kids': ['अपने बच्चों के बारे में पूछें', 'ನಿಮ್ಮ ಮಕ್ಕಳ ಬಗ್ಗೆ ಕೇಳಿ'],
  'Ask about classes, fees, attendance…': ['क्लास, फ़ीस, हाज़िरी के बारे में पूछें…', 'ತರಗತಿ, ಶುಲ್ಕ, ಹಾಜರಾತಿ ಬಗ್ಗೆ ಕೇಳಿ…'],
  'Notifications': ['सूचनाएँ', 'ಅಧಿಸೂಚನೆಗಳು'], 'Looking at your records…': ['आपके रिकॉर्ड देख रहे हैं…', 'ನಿಮ್ಮ ದಾಖಲೆಗಳನ್ನು ನೋಡುತ್ತಿದ್ದೇವೆ…'],
  // profile
  'Family profile': ['परिवार प्रोफ़ाइल', 'ಕುಟುಂಬದ ಪ್ರೊಫೈಲ್'], 'Your details': ['आपकी जानकारी', 'ನಿಮ್ಮ ವಿವರಗಳು'], 'Save': ['सेव करें', 'ಉಳಿಸಿ'],
  'Children': ['बच्चे', 'ಮಕ್ಕಳು'], 'Add': ['जोड़ें', 'ಸೇರಿಸಿ'], '+ Guardian': ['+ अभिभावक', '+ ಪಾಲಕರು'], 'Your societies': ['आपकी सोसाइटी', 'ನಿಮ್ಮ ಸೊಸೈಟಿಗಳು'],
  'Manage': ['बदलें', 'ನಿರ್ವಹಿಸಿ'], 'WhatsApp reminders': ['WhatsApp रिमाइंडर', 'WhatsApp ನೆನಪುಗಳು'], 'Language': ['भाषा', 'ಭಾಷೆ'],
  'Add a child': ['बच्चा जोड़ें', 'ಮಗುವನ್ನು ಸೇರಿಸಿ'], "Child's full name": ['बच्चे का पूरा नाम', 'ಮಗುವಿನ ಪೂರ್ಣ ಹೆಸರು'], 'Date of birth': ['जन्म तिथि', 'ಹುಟ್ಟಿದ ದಿನಾಂಕ'],
  'School grade': ['कक्षा', 'ತರಗತಿ (ಶಾಲೆ)'],
  // coach
  'Active students': ['सक्रिय छात्र', 'ಸಕ್ರಿಯ ವಿದ್ಯಾರ್ಥಿಗಳು'], 'Confirmed this month': ['इस महीने प्राप्त', 'ಈ ತಿಂಗಳು ಸ್ವೀಕರಿಸಿದ್ದು'],
  'Outstanding dues': ['बकाया राशि', 'ಬಾಕಿ ಮೊತ್ತ'], 'Needs your attention': ['आपका ध्यान चाहिए', 'ನಿಮ್ಮ ಗಮನಕ್ಕೆ'], 'Mark attendance': ['हाज़िरी लगाएँ', 'ಹಾಜರಾತಿ ಹಾಕಿ'],
  'Send an announcement': ['घोषणा भेजें', 'ಪ್ರಕಟಣೆ ಕಳುಹಿಸಿ'], 'Revenue and attendance reports': ['कमाई और हाज़िरी रिपोर्ट', 'ಆದಾಯ ಮತ್ತು ಹಾಜರಾತಿ ವರದಿ'],
  'Add a batch or student': ['बैच या छात्र जोड़ें', 'ಬ್ಯಾಚ್ ಅಥವಾ ವಿದ್ಯಾರ್ಥಿ ಸೇರಿಸಿ'], 'Your classes': ['आपकी क्लासें', 'ನಿಮ್ಮ ತರಗತಿಗಳು'],
  'New batch': ['नया बैच', 'ಹೊಸ ಬ್ಯಾಚ್'], 'Societies': ['सोसाइटी', 'ಸೊಸೈಟಿಗಳು'], 'Students': ['छात्र', 'ವಿದ್ಯಾರ್ಥಿಗಳು'], 'Add student': ['छात्र जोड़ें', 'ವಿದ್ಯಾರ್ಥಿ ಸೇರಿಸಿ'],
  'Invite parents': ['अभिभावकों को बुलाएँ', 'ಪೋಷಕರನ್ನು ಆಹ್ವಾನಿಸಿ'], 'Announce': ['घोषणा', 'ಪ್ರಕಟಣೆ'], 'Upcoming classes': ['आने वाली क्लासें', 'ಮುಂಬರುವ ತರಗತಿಗಳು'],
  'Extra class': ['अतिरिक्त क्लास', 'ಹೆಚ್ಚುವರಿ ತರಗತಿ'], 'Cancel': ['रद्द करें', 'ರದ್ದುಗೊಳಿಸಿ'], 'Schedule 4 more weeks': ['4 हफ़्ते और जोड़ें', 'ಇನ್ನೂ 4 ವಾರ ಸೇರಿಸಿ'],
  'Fee': ['फ़ीस', 'ಶುಲ್ಕ'], 'Approve': ['मंज़ूर करें', 'ಅನುಮೋದಿಸಿ'], 'Schedule': ['शेड्यूल', 'ವೇಳಾಪಟ್ಟಿ'], 'Venue': ['जगह', 'ಸ್ಥಳ'], 'Ages': ['उम्र', 'ವಯಸ್ಸು'],
  'Mark everyone present': ['सबको उपस्थित करें', 'ಎಲ್ಲರನ್ನೂ ಹಾಜರು ಮಾಡಿ'], 'Then tap only the exceptions. Parents are notified automatically.': ['फिर सिर्फ़ अपवाद बदलें। अभिभावकों को अपने-आप सूचना जाएगी।', 'ನಂತರ ಹೊರತುಪಡಿಸಿದವರನ್ನು ಮಾತ್ರ ಬದಲಿಸಿ. ಪೋಷಕರಿಗೆ ತಾನಾಗಿ ತಿಳಿಸಲಾಗುತ್ತದೆ.'],
  'Class': ['क्लास', 'ತರಗತಿ'], 'To confirm': ['पुष्टि बाकी', 'ದೃಢೀಕರಿಸಬೇಕಾದವು'], 'Unpaid fees': ['बकाया फ़ीस', 'ಪಾವತಿಯಾಗದ ಶುಲ್ಕ'],
  'Recently confirmed': ['हाल में पुष्टि हुई', 'ಇತ್ತೀಚೆಗೆ ದೃಢಪಟ್ಟವು'], 'Not received': ['नहीं मिला', 'ಸ್ವೀಕರಿಸಿಲ್ಲ'], 'Confirm received': ['मिल गया, पुष्टि करें', 'ಸ್ವೀಕರಿಸಿದೆ, ದೃಢೀಕರಿಸಿ'],
  'Reports': ['रिपोर्ट', 'ವರದಿಗಳು'], 'Revenue and attendance': ['कमाई और हाज़िरी', 'ಆದಾಯ ಮತ್ತು ಹಾಜರಾತಿ'], 'Money received': ['प्राप्त राशि', 'ಸ್ವೀಕರಿಸಿದ ಹಣ'],
  'Outstanding': ['बकाया', 'ಬಾಕಿ'], 'Coach profile': ['कोच प्रोफ़ाइल', 'ತರಬೇತುದಾರರ ಪ್ರೊಫೈಲ್'], 'Verification': ['सत्यापन', 'ಪರಿಶೀಲನೆ'],
  'Save profile': ['प्रोफ़ाइल सेव करें', 'ಪ್ರೊಫೈಲ್ ಉಳಿಸಿ'], 'Send': ['भेजें', 'ಕಳುಹಿಸಿ'], 'Title': ['शीर्षक', 'ಶೀರ್ಷಿಕೆ'], 'Message': ['संदेश', 'ಸಂದೇಶ'],
  'Share on WhatsApp': ['WhatsApp पर भेजें', 'WhatsApp‌ನಲ್ಲಿ ಹಂಚಿ'], 'Copy link': ['लिंक कॉपी करें', 'ಲಿಂಕ್ ನಕಲಿಸಿ'],
  // admin
  'Society overview': ['सोसाइटी का सारांश', 'ಸೊಸೈಟಿ ಸಾರಾಂಶ'], 'Residents on the app': ['ऐप पर निवासी', 'ಆ್ಯಪ್‌ನಲ್ಲಿ ನಿವಾಸಿಗಳು'],
  'Approved coaches': ['मंज़ूर कोच', 'ಅನುಮೋದಿತ ತರಬೇತುದಾರರು'], 'Active batches': ['सक्रिय बैच', 'ಸಕ್ರಿಯ ಬ್ಯಾಚ್‌ಗಳು'], 'Children enrolled': ['नामांकित बच्चे', 'ದಾಖಲಾದ ಮಕ್ಕಳು'],
  'Coaches waiting for approval': ['मंज़ूरी के इंतज़ार में कोच', 'ಅನುಮೋದನೆ ಕಾಯುತ್ತಿರುವ ತರಬೇತುದಾರರು'], 'What runs here': ['यहाँ क्या चलता है', 'ಇಲ್ಲಿ ಏನು ನಡೆಯುತ್ತದೆ'],
  'Run now': ['अभी चलाएँ', 'ಈಗ ಚಲಾಯಿಸಿ'], 'Add resident': ['निवासी जोड़ें', 'ನಿವಾಸಿ ಸೇರಿಸಿ'], 'Reject': ['अस्वीकार करें', 'ತಿರಸ್ಕರಿಸಿ'], 'Approve coach': ['कोच मंज़ूर करें', 'ತರಬೇತುದಾರರನ್ನು ಅನುಮೋದಿಸಿ'],
  'Add a coach to this society': ['इस सोसाइटी में कोच जोड़ें', 'ಈ ಸೊಸೈಟಿಗೆ ತರಬೇತುದಾರರನ್ನು ಸೇರಿಸಿ'], 'Add an activity': ['गतिविधि जोड़ें', 'ಚಟುವಟಿಕೆ ಸೇರಿಸಿ'],
  'No pending coaches': ['कोई कोच इंतज़ार में नहीं', 'ಯಾವುದೇ ಬಾಕಿ ಇಲ್ಲ'], 'All clear': ['सब ठीक', 'ಎಲ್ಲ ಸರಿ'], 'Activities ›': ['गतिविधियाँ ›', 'ಚಟುವಟಿಕೆಗಳು ›'],
  'Up to date': ['अप टू डेट', 'ನವೀಕೃತ'], 'All fees are paid': ['सारी फ़ीस भर दी गई', 'ಎಲ್ಲ ಶುಲ್ಕ ಪಾವತಿಯಾಗಿದೆ'], 'Nothing to confirm': ['पुष्टि के लिए कुछ नहीं', 'ದೃಢೀಕರಿಸಲು ಏನೂ ಇಲ್ಲ'],
  'All caught up': ['सब हो गया', 'ಎಲ್ಲ ಮುಗಿದಿದೆ'], 'Everyone has paid': ['सबने भुगतान कर दिया', 'ಎಲ್ಲರೂ ಪಾವತಿಸಿದ್ದಾರೆ'],
  'Mobile number': ['मोबाइल नंबर', 'ಮೊಬೈಲ್ ಸಂಖ್ಯೆ'], 'Send OTP': ['OTP भेजें', 'OTP ಕಳುಹಿಸಿ'], 'Enter the code': ['कोड डालें', 'ಕೋಡ್ ನಮೂದಿಸಿ'],
  '6-digit code': ['6 अंकों का कोड', '6 ಅಂಕಿಯ ಕೋಡ್'], 'Verify and continue': ['पुष्टि करें और आगे बढ़ें', 'ದೃಢೀಕರಿಸಿ ಮುಂದುವರಿಸಿ'], 'Change number': ['नंबर बदलें', 'ಸಂಖ್ಯೆ ಬದಲಿಸಿ'],
  'Resend code': ['कोड दोबारा भेजें', 'ಕೋಡ್ ಮತ್ತೆ ಕಳುಹಿಸಿ'], 'Use email and password instead': ['ईमेल और पासवर्ड से साइन इन करें', 'ಇಮೇಲ್ ಮತ್ತು ಪಾಸ್‌ವರ್ಡ್ ಬಳಸಿ'],
  'Use my mobile number instead': ['मोबाइल नंबर से साइन इन करें', 'ಮೊಬೈಲ್ ಸಂಖ್ಯೆ ಬಳಸಿ'], 'Start again': ['फिर से शुरू करें', 'ಮತ್ತೆ ಪ್ರಾರಂಭಿಸಿ'],
  "New here? Same steps. We'll set up your account after the code.": ['नए हैं? यही करें। कोड के बाद खाता बन जाएगा।', 'ಹೊಸಬರೇ? ಇದೇ ಹಂತ. ಕೋಡ್ ನಂತರ ಖಾತೆ ಸಿದ್ಧವಾಗುತ್ತದೆ.'],
  'Email (optional, for receipts)': ['ईमेल (वैकल्पिक, रसीदों के लिए)', 'ಇಮೇಲ್ (ಐಚ್ಛಿಕ, ರಸೀದಿಗಳಿಗೆ)'], 'verified': ['सत्यापित', 'ದೃಢೀಕೃತ'],
  'Continue with my mobile number': ['मोबाइल नंबर से आगे बढ़ें', 'ಮೊಬೈಲ್ ಸಂಖ್ಯೆಯೊಂದಿಗೆ ಮುಂದುವರಿಸಿ'],
  'Settings': ['सेटिंग्स', 'ಸೆಟ್ಟಿಂಗ್‌ಗಳು'], 'Notifications': ['सूचनाएँ', 'ಅಧಿಸೂಚನೆಗಳು'], 'App': ['ऐप', 'ಆ್ಯಪ್'],
  'WhatsApp reminders, language, theme, help': ['WhatsApp रिमाइंडर, भाषा, थीम, मदद', 'WhatsApp ಜ್ಞಾಪನೆ, ಭಾಷೆ, ಥೀಮ್, ಸಹಾಯ'],
  'Help': ['मदद', 'ಸಹಾಯ'], 'How can we help?': ['हम कैसे मदद करें?', 'ನಾವು ಹೇಗೆ ಸಹಾಯ ಮಾಡಬಹುದು?'], 'Help & FAQ': ['मदद और सवाल-जवाब', 'ಸಹಾಯ ಮತ್ತು ಪ್ರಶ್ನೋತ್ತರ'],
  'Appearance': ['रंग-रूप', 'ನೋಟ'], '☀ Light': ['☀ लाइट', '☀ ಲೈಟ್'], '☾ Dark': ['☾ डार्क', '☾ ಡಾರ್ಕ್'], 'Questions, email us': ['सवाल, हमें ईमेल करें', 'ಪ್ರಶ್ನೆಗಳು, ನಮಗೆ ಇಮೇಲ್'],
  'Still need help?': ['अब भी मदद चाहिए?', 'ಇನ್ನೂ ಸಹಾಯ ಬೇಕೆ?'], 'Email us': ['हमें ईमेल करें', 'ನಮಗೆ ಇಮೇಲ್ ಮಾಡಿ'],
  "Email us and we'll reply within one working day. Your account details are added to the email so we can help faster.": ['हमें ईमेल करें, हम एक कार्यदिवस में जवाब देंगे। आपके खाते की जानकारी ईमेल में जुड़ जाती है ताकि हम जल्दी मदद कर सकें।', 'ನಮಗೆ ಇಮೇಲ್ ಮಾಡಿ, ಒಂದು ಕೆಲಸದ ದಿನದೊಳಗೆ ಉತ್ತರಿಸುತ್ತೇವೆ. ಬೇಗ ಸಹಾಯ ಮಾಡಲು ನಿಮ್ಮ ಖಾತೆಯ ವಿವರ ಇಮೇಲ್‌ನಲ್ಲಿ ಸೇರುತ್ತದೆ.'],
  'Getting started': ['शुरुआत', 'ಪ್ರಾರಂಭ'], 'Payments': ['भुगतान', 'ಪಾವತಿಗಳು'], 'Classes & attendance': ['क्लास और हाज़िरी', 'ತರಗತಿ ಮತ್ತು ಹಾಜರಾತಿ'], 'Account & privacy': ['खाता और गोपनीयता', 'ಖಾತೆ ಮತ್ತು ಗೌಪ್ಯತೆ'],
  'No answers matched. Try other words, or email us below.': ['कोई जवाब नहीं मिला। दूसरे शब्द आज़माएँ या नीचे ईमेल करें।', 'ಉತ್ತರ ಸಿಗಲಿಲ್ಲ. ಬೇರೆ ಪದ ಪ್ರಯತ್ನಿಸಿ ಅಥವಾ ಕೆಳಗೆ ಇಮೇಲ್ ಮಾಡಿ.'],
  // invite
  'Join this class': ['इस क्लास से जुड़ें', 'ಈ ತರಗತಿಗೆ ಸೇರಿ'], 'Who is joining?': ['कौन जुड़ रहा है?', 'ಯಾರು ಸೇರುತ್ತಿದ್ದಾರೆ?'],
  'Create a parent account': ['माता-पिता का अकाउंट बनाएँ', 'ಪೋಷಕರ ಖಾತೆ ತೆರೆಯಿರಿ'], 'I already have an account': ['मेरा अकाउंट पहले से है', 'ನನ್ನ ಖಾತೆ ಈಗಾಗಲೇ ಇದೆ'],
  // toasts
  'Coach informed': ['कोच को बता दिया', 'ತರಬೇತುದಾರರಿಗೆ ತಿಳಿಸಲಾಗಿದೆ'], 'Sent to coach for confirmation': ['पुष्टि के लिए कोच को भेजा', 'ದೃಢೀಕರಣಕ್ಕಾಗಿ ತರಬೇತುದಾರರಿಗೆ ಕಳುಹಿಸಲಾಗಿದೆ'],
  'Saved': ['सेव हो गया', 'ಉಳಿಸಲಾಗಿದೆ'], 'Sent to parents': ['अभिभावकों को भेजा', 'ಪೋಷಕರಿಗೆ ಕಳುಹಿಸಲಾಗಿದೆ'],
  'Live demo with sample data. One account can be both a parent and a coach.': ['नमूना डेटा के साथ लाइव डेमो। एक अकाउंट माता-पिता और कोच दोनों हो सकता है।', 'ಮಾದರಿ ಡೇಟಾದೊಂದಿಗೆ ಲೈವ್ ಡೆಮೊ. ಒಂದೇ ಖಾತೆ ಪೋಷಕ ಮತ್ತು ತರಬೇತುದಾರ ಎರಡೂ ಆಗಬಹುದು.'],
};

const PATTERNS = [
  [/^Good morning, (.+)$/, ['सुप्रभात, $1', 'ಶುಭೋದಯ, $1']],
  [/^Good afternoon, (.+)$/, ['नमस्ते, $1', 'ಶುಭ ಮಧ್ಯಾಹ್ನ, $1']],
  [/^Good evening, (.+)$/, ['शुभ संध्या, $1', 'ಶುಭ ಸಂಜೆ, $1']],
  [/^Hi (.+)$/, ['नमस्ते $1', 'ನಮಸ್ಕಾರ $1']],
  [/^(.+)'s snapshot$/, ['$1 का सारांश', '$1 ಅವರ ಸಾರಾಂಶ']],
  [/^(\d+) left$/, ['$1 बचीं', '$1 ಉಳಿದಿವೆ']],
  [/^(\d+) of (\d+) classes used$/, ['$2 में से $1 क्लास हो चुकीं', '$2 ರಲ್ಲಿ $1 ತರಗತಿ ಮುಗಿದಿದೆ']],
  [/^(\d+) attended this month$/, ['इस महीने $1 अटेंड कीं', 'ಈ ತಿಂಗಳು $1 ಹಾಜರು']],
  [/^(\d+) more this month$/, ['इस महीने $1 और', 'ಈ ತಿಂಗಳು ಇನ್ನೂ $1']],
  [/^(\d+) missed$/, ['$1 छूटीं', '$1 ತಪ್ಪಿವೆ']],
  [/^(\d+) seats left$/, ['$1 सीटें बाकी', '$1 ಸೀಟು ಉಳಿದಿವೆ']],
  [/^Due (.+)$/, ['देय $1', 'ಬಾಕಿ ದಿನಾಂಕ $1']],
  [/^Activities in (.+)$/, ['$1 में गतिविधियाँ', '$1 ನಲ್ಲಿ ಚಟುವಟಿಕೆಗಳು']],
  [/^Pay (₹[\d,]+)$/, ['$1 का भुगतान करें', '$1 ಪಾವತಿಸಿ']],
  [/^(.+) · (\d+) batch(es)?$/, ['$1 · $2 बैच', '$1 · $2 ಬ್ಯಾಚ್']],
  [/^Resend code in (\d+)s$/, ['$1 सेकंड में कोड दोबारा भेजें', '$1 ಸೆಕೆಂಡ್‌ನಲ್ಲಿ ಮತ್ತೆ ಕಳುಹಿಸಿ']],
  [/^(\d+) messages? sent$/, ['$1 संदेश भेजे गए', '$1 ಸಂದೇಶ ಕಳುಹಿಸಲಾಗಿದೆ']],
  [/^Nothing new to send right now$/, ['अभी भेजने को कुछ नया नहीं', 'ಈಗ ಕಳುಹಿಸಲು ಹೊಸದೇನೂ ಇಲ್ಲ']],
  [/^(\d+) payments? to confirm$/, ['$1 भुगतान की पुष्टि बाकी', '$1 ಪಾವತಿ ದೃಢೀಕರಿಸಬೇಕಿದೆ']],
];

let LANG = localStorage.getItem('aah_lang') || 'en';
const idx = () => (LANG === 'hi' ? 0 : LANG === 'kn' ? 1 : -1);

function tr(text) {
  const i = idx();
  if (i < 0) return null;
  const key = text.trim();
  if (!key) return null;
  if (T[key]) return text.replace(key, T[key][i]);
  for (const [re, out] of PATTERNS) {
    if (re.test(key)) return text.replace(key, key.replace(re, out[i]));
  }
  return null;
}

function translateNode(root) {
  if (idx() < 0 || !root) return;
  if (root.nodeType === 3) { const t = tr(root.data); if (t !== null && t !== root.data) root.data = t; return; }
  if (root.nodeType !== 1 || root.closest('[data-no-i18n]')) return;
  const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT | NodeFilter.SHOW_ELEMENT);
  let n = root;
  while (n) {
    if (n.nodeType === 3) {
      const t = tr(n.data);
      if (t !== null && t !== n.data) n.data = t;
    } else if (n.nodeType === 1) {
      for (const attr of ['placeholder', 'aria-label', 'title']) {
        const v = n.getAttribute && n.getAttribute(attr);
        if (v) { const t = tr(v); if (t !== null) n.setAttribute(attr, t); }
      }
    }
    n = walker.nextNode();
  }
}

new MutationObserver((muts) => {
  if (idx() < 0) return;
  for (const m of muts) m.addedNodes.forEach(translateNode);
}).observe(document.documentElement, { childList: true, subtree: true });

function setLang(l) {
  LANG = l;
  localStorage.setItem('aah_lang', l);
  document.documentElement.lang = l;
  if (typeof route === 'function') route();
}
document.documentElement.lang = LANG;

const langPicker = () => `<div class="langpick" role="group" aria-label="Language" data-no-i18n>${Object.entries(LANGS).map(([k, v]) =>
  `<button type="button" class="${k === LANG ? 'on' : ''}" aria-pressed="${k === LANG}" onclick="setLang('${k}')">${v}</button>`).join('')}</div>`;
