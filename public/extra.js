/* Aanvullingen bij de woorden uit data.js, na het nalezen door een kenner van het Hongaars. De sleutel is het Hongaarse woord uit data.js; dat verandert nooit, want het is de sleutel van de voortgang.
   TOON: zo staat het woord op het scherm, met ! bij een groet en ? bij een vraagwoord. Wie zelf schrijft, mag het leesteken weglaten.
   Staan er twee kaarten met hetzelfde woord (mi? en mi), dan krijgt de tweede een sleutel met uitleg erachter. */
const TOON={
'szia':'szia!',
'sziasztok':'sziasztok!',
'jó napot':'jó napot!',
'jó reggelt':'jó reggelt!',
'jó estét':'jó estét!',
'jó éjszakát':'jó éjszakát!',
'viszontlátásra':'viszontlátásra!',
'jó étvágyat':'jó étvágyat!',
'egészségedre':'egészségedre!',
'jó utat':'jó utat!',
'gratulálok':'gratulálok!',
'ki':'ki?',
'mi':'mi?',
'hol':'hol?',
'hová':'hová?',
'honnan':'honnan?',
'mikor':'mikor?',
'miért':'miért?',
'hogyan':'hogyan?',
'mennyi':'mennyi?',
'melyik':'melyik?',
'mi (többes szám)':'mi'
};
/* VERWANT: een verwant woord dat bij het voorbeeld staat, met de vertaling in nl, fr, en, de, ru, sr. Een werkwoord staat in de woordenboekvorm, met de infinitief als vertaling.
   Daarna kan een zin volgen: Hongaars met het woord tussen [ ], en dezelfde zes talen. */
const VERWANT={
'egészséges':['egészség','gezondheid','santé','health','Gesundheit','здоровье','zdravlje'],
'köhögés':['köhög','hoesten','tousser','to cough','husten','кашлять','kašljati'],
'indulás':['indul','vertrekken','partir','to depart','abfahren','отправляться','polaziti',['A vonat 7-kor [indul].','De trein vertrekt om 7 uur.','Le train part à 7 heures.','The train leaves at 7.','Der Zug fährt um 7 Uhr ab.','Поезд отправляется в 7 часов.','Voz polazi u 7 sati.']],
'érkezés':['érkezik','aankomen','arriver','to arrive','ankommen','прибывать','dolaziti'],
'utazás':['utazik','reizen','voyager','to travel','reisen','путешествовать','putovati'],
'nyaralás':['nyaral','op vakantie zijn','être en vacances','to be on holiday','Urlaub machen','отдыхать в отпуске','letovati'],
'kirándulás':['kirándul','een uitstap maken','faire une excursion','to go on an outing','einen Ausflug machen','ездить на экскурсию','ići na izlet'],
'lovaglás':['lovagol','paardrijden','faire du cheval','to ride a horse','reiten','ездить верхом','jahati'],
'horgászat':['horgászik','hengelen','pêcher à la ligne','to fish','angeln','рыбачить','pecati']
};
