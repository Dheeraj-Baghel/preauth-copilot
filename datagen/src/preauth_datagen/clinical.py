"""Invented episode briefs and negotiated procedure package catalogue.

Texts describe fixtures, not care protocols. Diagnosis compatibility here is
only the set of expected pairs in this benchmark, not a clinical knowledge base.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Episode:
    dx: str
    diagnosis: str
    treatment: str
    service: str
    nights: int
    package_base: int | None
    history: str
    examination: str
    investigation: str
    finding: str
    course: str
    drug_charge: str
    operation_fee: int = 0
    implant: tuple[str, int] | None = None
    accident: bool = False


EPISODES = {
    'APP': Episode(
        'K35.8', 'Acute appendicitis', 'Laparoscopic appendicectomy', 'General Surgery',
        2, 83000, 'Pain migrated from the umbilicus to the right iliac fossa over 18 hours. Nausea and poor oral intake.',
        'T 37.9 C; focal right iliac fossa guarding; no diffuse rigidity.', 'USG abdomen (focused RIF)',
        'Blind-ending noncompressible appendix 8.4 mm with periappendiceal fat changes. No collection.',
        'Inflamed non-perforated appendix removed. Tolerating diet; port sites dry.', 'Cefuroxime vial', 29500),
    'CHOL': Episode(
        'K80.2', 'Symptomatic gallbladder stones', 'Laparoscopic cholecystectomy', 'General Surgery',
        2, 96000, 'Recurrent post-prandial right upper quadrant pain without jaundice.',
        'Afebrile; mild right hypochondrial tenderness; no guarding.', 'USG hepatobiliary system',
        'Mobile gallstones, largest 14 mm; no wall oedema or ductal dilatation.',
        'Uncomplicated laparoscopic cholecystectomy. No drain retained; oral diet tolerated.',
        'Cefazolin vial', 33000),
    'HER': Episode(
        'K40.9', 'Reducible right inguinal hernia', 'Open mesh repair, right inguinal hernia', 'General Surgery',
        2, 92000, 'Right groin swelling on standing for four months; disappears on lying down.',
        'Reducible cough impulse above inguinal ligament; abdomen soft.', 'USG right groin, dynamic',
        'Fat-containing right inguinal hernia with Valsalva; reducible. No bowel obstruction.',
        'Mesh repair completed. Wound clean and patient ambulant.', 'Paracetamol infusion',
        28500, ('Polypropylene hernia mesh', 9800)),
    'CAT': Episode(
        'H25.9', 'Age-related cataract, right eye', 'Right phacoemulsification with foldable IOL', 'Ophthalmology',
        1, 67000, 'Gradual painless blur in the right eye interfering with reading and glare at night.',
        'Visual acuity right 6/36; lens opacity on slit lamp; no acute inflammation.', 'Slit lamp and IOL biometry',
        'Right visually significant lens opacity; axial length 23.4 mm; foldable IOL planned.',
        'Phacoemulsification and right posterior chamber lens insertion completed; cornea clear at review.',
        'Moxifloxacin ophthalmic solution', 23000, ('Foldable acrylic IOL - right eye', 12900)),
    'URS': Episode(
        'N20.1', 'Distal ureteric calculus', 'Ureteroscopy with lithotripsy and stent', 'Urology',
        2, 112000, 'Colicky left flank pain radiating to groin; persistent despite oral analgesia.',
        'Left loin tenderness, afebrile; no peritoneal signs.', 'NCCT KUB',
        'Left distal ureteric calculus 8 mm with mild upstream hydroureteronephrosis.',
        'Stone fragmented and retrieved; stent in situ. Pain controlled.', 'Diclofenac ampoule',
        36500, ('Double J ureteric stent', 6800)),
    'PCNL': Episode(
        'N20.0', 'Right renal calculus', 'Percutaneous nephrolithotomy', 'Urology',
        3, 153000, 'Recurrent right loin pain and microscopic haematuria.',
        'Right renal angle tender; stable vitals; abdomen otherwise soft.', 'CT KUB stone study',
        'Right renal pelvic calculus 22 mm with mild pelvicalyceal fullness.',
        'Renal stone cleared percutaneously. Afebrile and voiding after catheter removal.', 'Cefuroxime vial',
        43000, ('Double J ureteric stent', 7200)),
    'HAEM': Episode(
        'K64.9', 'Symptomatic haemorrhoids', 'Excisional haemorrhoidectomy', 'Colorectal Surgery',
        2, 76000, 'Intermittent fresh bleeding on defaecation with prolapse.',
        'Prolapsing internal cushions; no active large-volume bleed.', 'Proctoscopy',
        'Internal haemorrhoidal cushions. No distal rectal mass visualised.',
        'Excision completed without active bleeding. Bowel regimen discussed.', 'Paracetamol infusion', 25000),
    'TKR': Episode(
        'M17.1', 'Primary knee osteoarthritis, right', 'Right total knee arthroplasty', 'Orthopaedics',
        5, 282000, 'Progressive disabling right knee pain despite physiotherapy and analgesia.',
        'Varus deformity with restricted flexion and crepitus. Distal perfusion preserved.',
        'Weight-bearing X-ray, right knee', 'Severe medial joint-space loss with osteophytes and sclerosis.',
        'Primary cemented right knee arthroplasty. Mobilising with a walker before discharge.',
        'Cefazolin vial', 68500, ('Cemented knee implant set - right', 106000)),
    'ORIF': Episode(
        'S52.5', 'Displaced fracture of distal radius', 'Open reduction and volar plate fixation', 'Orthopaedics',
        2, 118000, 'Slipped on stairs this morning, landing on the outstretched left hand.',
        'Swollen left wrist with deformity. Capillary refill and finger sensation intact.',
        'X-ray wrist, AP and lateral', 'Displaced distal radial fracture with dorsal angulation.',
        'Alignment restored using volar plate. Distal neurovascular examination remained normal.',
        'Paracetamol infusion', 31500, ('Volar locking plate with screws', 22600), accident=True),
    'CAP': Episode(
        'J18.9', 'Community-acquired pneumonia', 'Inpatient pneumonia care', 'Internal Medicine',
        4, 66000, 'Four days of fever and productive cough, followed by new breathlessness.',
        'T 38.6 C, RR 26/min; fine right basal crackles, SpO2 92% on room air.', 'Chest radiograph, PA view',
        'Patchy air-space consolidation at the right base; no pleural effusion.',
        'Oxygen requirement resolved; afebrile before discharge and able to walk unassisted.', 'Ceftriaxone vial'),
    'DEN': Episode(
        'A97.0', 'Dengue without warning signs', 'Inpatient hydration and monitoring', 'Internal Medicine',
        3, 48000, 'Fever with myalgia and poor intake. No bleeding, abdominal pain or persistent vomiting.',
        'Warm peripheries; postural symptoms, no abdominal tenderness.', 'Dengue antigen and CBC panel',
        'NS1 reactive; platelets 104000 /uL; haematocrit 42%. No haemoconcentration on serial sample.',
        'Oral intake and platelet trend improved. No haemorrhage observed.', 'Paracetamol tablet'),
    'CHF': Episode(
        'I50.9', 'Acute decompensated heart failure', 'Inpatient heart-failure stabilisation', 'Cardiology',
        4, 92000, 'Worsening breathlessness and orthopnoea over three nights, with ankle swelling.',
        'Bibasal crepitations, raised JVP and pedal oedema; oxygen required at presentation.',
        'Transthoracic echocardiogram', 'Global LV systolic dysfunction; estimated LVEF 35%. No pericardial fluid.',
        'Decongested with monitored inpatient care; oxygen no longer required at discharge.', 'Furosemide ampoule'),
    'DM': Episode(
        'E11.9', 'Type 2 diabetes with persistent hyperglycaemia', 'Inpatient glycaemic stabilisation',
        'Internal Medicine', 2, 50000, 'Several days of thirst and high home glucose readings. No vomiting.',
        'Clinically dehydrated but oriented; no Kussmaul breathing.', 'Glucose, ketones and HbA1c',
        'Serum glucose 346 mg/dL; venous pH 7.37; circulating ketones not elevated; HbA1c 9.4%.',
        'Hydration restored; no documented acute metabolic complication. Home monitoring reviewed.',
        'Human insulin charge'),
    'AST': Episode(
        'J45.9', 'Asthma exacerbation', 'Inpatient bronchodilator and oxygen monitoring', 'Pulmonology',
        2, 43000, 'Acute wheeze and chest tightness after upper respiratory symptoms.',
        'Diffuse expiratory wheeze; speaks in phrases. Initial PEF 54% of personal best.',
        'Serial peak expiratory flow', 'Initial PEF 210 L/min; repeat after treatment 295 L/min.',
        'Wheeze settled; oxygenation and peak flow improved. Inhaler technique reviewed.', 'Salbutamol nebule'),
    'COPD': Episode(
        'J44.9', 'COPD exacerbation', 'Inpatient COPD stabilisation', 'Pulmonology', 4, 84000,
        'Known obstructive airway disease with increased sputum and breathlessness over three days.',
        'Prolonged expiration, bilateral wheeze; respiratory rate 27/min.', 'ABG and chest radiograph',
        'PaCO2 51 mmHg; pH 7.35. Hyperinflated lungs without focal consolidation.',
        'Work of breathing improved and saturations returned to baseline. Ambulating on ward.', 'Ipratropium nebule'),
    'EVAL': Episode(
        'R10.4', 'Nonspecific abdominal pain', 'Diagnostic observation and evaluation only', 'Internal Medicine',
        1, None, 'Intermittent abdominal discomfort for two months. Elective admission for tests only.',
        'Afebrile; abdomen soft and non-tender; no acute distress.', 'USG abdomen (screening)',
        'No focal sonographic abnormality. No free fluid.',
        'Diagnostic testing completed. No inpatient therapeutic intervention performed.', ''),
}
