# LedgerSync: UI + Tally bot (ek link)

## Pehle
MongoDB Atlas > Database Access mein purana password badlein (wo TallySync.exe ke andar hai).
GitHub se TallySync.exe aur static/LedgerSyncConnector.exe hatayein. Atlas > Network Access mein 0.0.0.0/0 allow karein.

## Render deploy
1. Ye folder GitHub repo mein daalein.
2. Render > New > Blueprint > repo chunein.
3. MONGO_URI (naya password), GEMINI_API_KEY, ADMIN_PASSWORD bharein.

## Admin
Login page > Admin. Settings tab mein WhatsApp number (91XXXXXXXXXX), Instagram username, Gmail aur pack price daalein.

## Client
Admin license banata hai (purane clients ko credits add karein). Client key se login karta hai.
Tally PC par: Python install karein, naya connector.zip kholein, start.bat chalayein. Purana connector band kar dein.
GitHub par push ke baad Actions se LedgerSyncConnector2.exe ban jata hai.
Tally: F1 > Settings > Connectivity > Both, port 9000.

1 naya bill padhna = 1 credit. Wahi file dobara free, fail hone par credit nahi kat-ta.
