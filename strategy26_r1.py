"""Fixed-rule index/premium research on previously observed events, not independent validation."""
from datetime import timedelta
import hashlib
import json
from strategy24_r1 import confirmation, aligned
from strategy23_r1 import ema
from strategy_premium_r1 import quality, IST
from strategy_risk_r1 import stamp
from strategy_mapping_r1 import evaluate
from strategy_bulk_r1 import SAFE, opportunities
from supabase_history import digest
BUILD='R1-20261128-strategy26-warmup1'
SAFETY={**SAFE,'build':BUILD}
KEY='NSE_INDEX|Nifty 50'
EXPECTED_DATASET='4933ca8ee284006256f2e8736b8b85f474d919daad7e2e9434cce1844bd9ee69'
EXPECTED_COUNT=181
EXPECTED_EVENT_HASHES=('a4ed2163918e76a8699b821101b6e0ba46d907c7759c60f479fc4c099af74542', '233967ce2692bea3a056f84350880f2b8bc25cc83e72bd7ab7578633ce2b3fa5', '6182025217fe7b06640bc106a0f0d04c08276555678ac7601ac2c66b46210059', '20375785fd61f220004048cdc6becc43172cb040d41745f18bad215261fd8252', '34921a4b278e7f2d3133149d1a61099ac2a5de20a2d4b872c950b5f0f16d4e76', '7ede6f33fc6a5c044654b00a815ab8311e8b4592f89e746ba4829cff4735a895', '041801b798c9881ee8b60e966a848e11a209bd99d6257168dd31dda6c477dbe4', 'a90a99e0afaa0899434945cee2ad5ca4928bdf1de24d3c42998cc5472e1cb7af', '5635bba42a4ab4b7a882d4ca1453e914236b9241ba5d9667a344588db69a472e', 'b0750023c7a4966abe1d14bfcbf0aa730a7f4cbed5a5a7a993af21a79203c47c', '6d4a78b48302834c946a12fa54eaf955b7771f5f3d7aacf28da50f5e240bd022', 'e0dacaeb26873e7abd617b45438591687be82d14948bdf26b3e366eaa0711233', 'f1a4d45795a41846b8f7b356bf55c156b68a3838670ba9385c979f5265fe0782', 'b907d902618fea74eb9dc00a7a6deec90eb3a46fdb8639be6c54e0141f0526c6', '400f0dfe993b3a4fa932b50b4fe3698037fdc27f3a99dad21215f64a1108d768', '06a70a0b525f95a8847e6a2b71c9e875320aa86ed740e3753f3ba6caecde8d85', 'bd9bb82674021f509eac6c4328d6a073ad3ba722a34babe5e21df0d196eb95c8', '57e3446c1a08eab59cd4796e6aa54ae337268b45c0bd56b242fc2491fca1c928', 'bb79d6a326a93bd743864267644739c4f37f11615ca397d324eff9c30cb246cd', '7cda86f2cd3aa96c62292b3e58df6f1fdf376cb664832c3b07888fffb0b49dbd', '4fd9e34a23b4c93844d073376ac22c771ea64ca913f643c2530182a539dca1f3', '31209e2d23f55d1cb71fce4d301b6c82afdffe8ac48efee95d1f2374de9f4541', 'a2fd763cd6f4423be3bea259be0f6bbd15f3cf0cf2ad63627073ad226ae9e25e', 'ee8e45451294c203c6b59257ee4f10e9f585510174ff3e3b668111003030e8fd', 'ce0283ebc85784f61b611cfb2625ef8ee1a256f53a3e7b694c34973cdb78711b', 'faefa6864cf3faa64a640624a2834b3894e0c221a6826f007944fd91fb12efbf', '9f32ccaeeaa4887a7e32d2e58a1b7f853047971553167aa8c03e6d1b324b972c', '229936d15c9acea518a8bf47d10c711c586817a66d2c8d25ca2c402a8c4f24dc', 'bebbebdfe049aa8c400ebbb6a3d72ca0cb1431b36ab35f6682e45a0400421b6f', '683f58b32cb22bd2556a067dac8f06882286323c6594800fc2a7f2b677d4b885', '8fe1f60d6e4a64df7a608e6f1879056240565327aa362cc36e90fd690ced2f5c', '07e16bd7d876265b50fddb75ab0176df476449f2b95411a2afe7db9be04310fa', '6332b3ab888bbfdf2eb09d75e6db6506c79f103b7b6e74eff1c5f5bf6229a546', '06ed187f96707f7e5403a263e8ba93e123597a148e6db4a8e1d7fd62212e1bb4', '93491bb3e73b769ea6658e53e37b12acab90a905d6cb3e2752ca69315aeafe9a', '28e48478eb401696199f62cb0e985be839106a0b37b3f0df32f1920456c4d5cc', '9fffdea70bca71798964bc95a78929c80b0d71dfd42e812820f9a6739bd11394', '0834e7b6054e78d968df6f7161158a9e7b1edb1a1f8d470da5ac515327e3d8c0', '01bcd489aab502a7ef087e16d8547d7cb83420225dbb3163f9a25408f0266aa0', '07737b7e8fb8f155d57a0bbe374d04a99f844521737907e2a2a514af154c15fd', '5de83917fc5c587ac6f108d6272b598628e50f92f41a3af1d37d22e76ab4a02d', '5fceb070e2f83f438e989febf56d71cbda7acc2c8f9b4e5f1515503f2ad86f68', '620cd0a4079f994434b20512271dc4b23ded200b34d98f316972c4e8d70138eb', 'fa6400f66a1231138d240f3f873bf09907f056278aab341517a5a65483d33314', '09776b9b19bc9c8329a916a7e1e3d284c1f495b82f3bf2775411927adc61d330', '75ceaaf86e0e4362372e4a899395be007cc84cfaa858b65e6310bd23c77507b3', '763c8478e2aa5574b5b856d542c762e9d8484f1ea3ffa3b8c6879127ad23cd47', '707df2122d60773b84a8430c7aa7a10ea5d30a949d9c61685cf1873bc8dc90b5', '90bcef804aa96ebc98fe4fcf7434fb2aad2fa1f8838cdd9fa5289f262899fe33', '9f251c80f1d99541dc82ee29c6326608f87ad25858634f62f340e231151e696e', '8fed048ba9488616a5d4507091fc3d317b05f7eaf06402c52a21dfbd10695f9e', '7e2a6c457f352d0d1ee7a06e6be85a6b733796f81e8a008318e8f1a5cf152381', '3eab2fae999ef623ec656db2e976ebf4545373e040e6653b8c12e19db88e82b4', '2fcf3238bb657a6842cb16f421117a4f7cc6404ba3ec3873835e27803932d554', '89040bf67c954859c7ca99d062876d293ecf9416f99f31a4eb1d4e0f575346eb', '27b1cb535037120164def1ff9260d845534fa9cc447d553a9ac56fd39afac58d', '5112efd1fd0b53fb436c1752b29b4428fe5249174ef39094454085d2451878f7', '22f43969ed37b3b4efb4bbf7fc53a3ff0a548ae67414e3205d4406dac694d555', '90308aa5fc9f8ed67cb37fce9d39ad4179a54bb019468fea1d2bcf4b91921d94', '20bb9ba19a577cbfab5b1e6397ffba4f2471bf7d86294ff803f4fa10191e1406', '03480f06a6b80621d7ff9b3b613dd2975cd0817a23e5db7ba9c78b3230125908', '7c1954b8123b15d1e962d7410311d9d8bf15ea0c098a2c27b638eae9a7f54a63', 'b3ad5689d95f0fff7f08e6f197aebc643bff683a3077cff37c69a44ac3c4a6b2', 'eb663224d24b71f62cce1b754852973e04b98237489e1edb47e8f2028120d80c', 'b0f13e87fd6f2eb386fdd679a28205e3d8d40c1419181fc5b201e6b4b3a9c659', 'db2db68d7508a475fe7d2042c6286fedac978d646787a03a1b4794b13908f009', '458e24146d439fd373df85e907de2d378b19aa59432685bf852cacd22b1d69b4', 'b6e87f2ed008188edbf1965ac86f1dcc90323c141c33869519e690103fd70552', '007e87037ac053adc9d66defa38d07cadb2ff2d6f235908f1ef93dc6662f647c', 'edc0aa8f9482f59b58a1096b2dbe51f4ec163595920483b7de43675acc444591', 'aa97363ca39cd45e229952698bfecfc75a78bc88070a537a6621fe8162b662d2', '37077b9cb4c161e926fcce022019c0d6e2137e1b9b5275dc655f9538772d5e79', '3c2850d29bf919e5beaf127e76d60e80df40251eeaeac2892dd5d752b0c54a13', '75175ee3c901fd87e2b31cade45c2c83ec75265d7166ffbc0bb5a31dcc174ce6', 'a35c00ffe9419c9a83f16e31ed5040d31c35cc07b6d278af65be5aa8fd34c6ec', 'cbe06c3f2d40012b0e32537076126d5f40542fedb064298117c47070a0817818', '7ca1614f02e9f7b0c221a7fabd22be5f1f60d2222719e46b6a2b032bc5309f75', '2ce3e577e88312e4ca15f42ae8cc5dc3dbf35d0996701722c75e9cb1236a911e', 'f79d55ae64ed0c0ed02e88d71a12188aa932aa7e68fc0227eec52b4096990bd2', '1f55566ed93fbf0558e6b602e0ec23e33007c5ac9a66d2102455584ba4c887e8', '1a4d3d6ec5a6c1950081f9c5965231aeb66d7fba9b9aa5cb6528708198befe04', 'b885a4dd75697d5432bd1c68289bc317d6ad05e80fa5252eb98933c44d21ce83', '25cf3970424a9f83567075a6ce90b8b699872e3a1add4dc3b0294009343fe792', 'b1919ba04ff3db00f92547f68073b4f351875e38f8168542cff78f30ccad1b2e', '9c29b022f30b1b6ade5b0e1ebba561df625a946a72fb53a68480ee08fc45296e', '03449de38d57eb7f1f5bf717f88fcc979d984cb0c664372bc7167b1e2ee216c7', '9fc1a2f92ac5dde0f64bba82e962ee125305747792656900ca7cd86f32c4475c', '1724add0094f68bb91311a9444be889acc5f4e9b19632619934bb6c06f18337a', 'a48c569e001299771d3190bcfff1c61e9bc4b092ff3f3a5fc951c82370958848', 'f163716c2251acb4a02f3f166ab3ee215ed90ff1278e6e9c51430ec9bf9a7524', '5046801763645eab9efe5d4688c9d60aa0c05864489900978ec5cd0ec5a48384', '5133ad6f5c1c632199144e54fc5bbfa502f46eeaa3a5db9763a3d6cd59ec85a1', 'e8c9c20c525894df834aeb78ccff163c3f94953fcd994265be618305e4ed5774', 'ef867975f971003f41c689799e44fdb7a98648ca9536af70c792f13357c9cfe0', '5b0e08b3d239f73e330b716a48c28b81c491bced4f0dc3cc702f81dc18f2c0ac', '670ea1f82b0d5372bf85ffdfb7e9e14422e200b048f15bc4387936b7d578550e', 'fb6a88aab619ff750e6715db65ecbbcf7e9b3494adb003ad60ba75a407d57f55', '090604ab8fe6a6977146ead274731e0736ee89ea4e3faa73db73078a37298257', '45ceb72e2ea81572748945710ff0eea05eb758c3ab9da81794acf07c573ce4ae', 'cb3aa1982568c54d054e237855c9648ddfba41ab15d911ff16dd35b2972261b3', '1d498959594505539f4b6945361ff0460a79f22be5b87f48bf5818854a2a6e2c', 'c7945c87636916bf0f0575e6b547542cb1c67289809f048ec5d8c016b78d4755', '573cfc2a46b174bbb64636c6e136661e63d799e7bc011c6806b11fd836258774', 'f71d360675da5cc1444c51cbb185a0a8ebab67a713065cb31c47315d55590f40', 'e6ee7bf62776e93e1f0ac2690872fdfa56553efec095c1c2e9748dd174280396', 'fbb63c52963dd4e9d803b35ebad471fe363403845eb7b7f20039ad24ea751a2e', '04cc700697c63312f852276cebd83d3b6cdaef240924769cfd73eafeb923b443', '567a975695000149b321eda550046fa2ee5a75f9e5736ad174140f4f9b6098ee', '568311433113413cd6d7a576bbf9396229cfe75b9d700060cd9b4d47ffa6d881', 'd858eeec05a2eacc369508bc6a2310c35fab5391680244026a3dc7ab1377676c', 'df5cfa6ee20e68c24e13f945d76a5aa0dcad67cb1d196b35d5137fc10ac6d218', '83089fafa111b08ee77c2a86f3f70d092c75ef807ea21492925df1459580a8e3', 'a7888d0711be8822cd0bb29f2b0b8de3e68e3fe22842e64d8dddbeb4175d06db', 'b634e2937442050e48dc42f5a6530c8a70e2df219d6cbd1fa623bd89360e8c75', '5e68978047fcf26365334bee2e568d77519e440f8d23cc3bbe230d7d79ca90fc', '89611cf27b949cb99144c1c7947c81b8d4951dde636fe9b07911ba1ea3e6a36b', '85c12e60b5047cc343d185e465ea2cf1c1e3e9988e103eca833edb6e234f010e', '0c9d12a74e041b54e20888c47b622bb38200895b2848df07c8ae499beebefec7', '18ea2ed6144359b3d0dd8600904d8fad53a4b876ef067eba18ca2b1d9e27e6d3', 'c6c0cd669ab753a02affd2580a26cf83d86db08a4c429a5f88d95a033f08cc8e', '2d37ad6b91c3cc4dd05bf0fe8b20cc6d7a7e297142429286e6c0c6ff747dc901', '327d73528ff198d67ef8b70cc8157609165a1d45d9921c803177e685dfc203f4', 'a81816ea6a8d50d32ca89d0becc13281935f7e0f9abce6ba2a537dfc4d5d97ec', 'add375c7caebfe044934069a3077a6cf03b7df574432d2f8558aed89db249443', 'e082bd6811c2504c55cc1c1a57280b693716bd93e68c9fa562ada154430222c2', 'bedcbd9408575259e386a7b9c1a872ea79b3ebee28a323a18c1dcbcfded288b0', '704471de1b50c7ffc0a1b2593575319e8e33811b6c285c812a6ac0c3dfa3c14f', '33dee4ebe9fb405115603578e993dc7102bb7fad4d6b6c5b76238d456000b325', '211c47fa5d5ba7dc233b74b7f4a5742a0fdaf040b72df1ea720492a777164f32', '77be49e27b01ab90c56bd439e6c91a6c8e89c06509a70711400aead21d566a70', 'f5cb99fbff11d9f590615af3da82337c648863c8b9fa04f39511c1680a3c8fa8', 'ba29f1bc8797b5eb8e512ce61184f112bd0328ca7907e744d0f408fca84b72b5', '78b46d5a8ed7a2f87fcf10910a8a781bc2469d9be7defb40275c0c143a2c85a8', '3ded266dfa7480c84acb883dbdad19a585f2f4f8e0e66dbf91c5b829452f7390', '331d960f94be3eadeb369d4f1d98d5a5a87d486a7e16bc24d4e8f29712fb8c83', 'c26b333c522c5fbc6d2aa86f3a4c2787db13d2f43867ccf51e6abf47dcddd53c', '02a9c2d91c6f63ab89690f9665dcbf2a315643ac8bef0403f020ab186549f8e5', '540718c0e3a838e38057e4e86c05fa5c9e78cf5606643a21320dc6971c612032', '022648fee0cede446311a0245c12d649b3b32ce1b2e423fca781a699e72f3e07', '85354c06dd7a9092001da671f38255b07172dbd840841b45413c57424cfe0494', 'c5a75a582ca94ac449ff1a3e8821ccb8ddef0a6f7e8c5d8d1ae4db08c05077be', '6c14f8351a11c9fb51119f51b0beebbbb3cee8eb87c515018d82c6cf684ef549', '7b2c4e213b8d9ed28d3ff68238ad49fa5fd726950565f84bf3339739d0bb9637', 'cb5ea4f5e8352b638ac322007244f4a077c31dd8768f881bec627a1478b2b2ac', 'b1726369131dbac123f5ecbc8d4f5e0f06c45c4270fbc4a1561d3b0e80d51bfd', 'a9a2face1c9ccee936c71447c4371f77a60655b6df6205c59fe256d93828f9e1', 'ce1f1e5391a99eb3998b768443b8dc553f86d15da8fa222edb65dffdb555cdf1', '72781402c88d2f5497bc2addf7e8df86707713cce49f8df5d15e29b90f211294', 'f8ad71f5b1a03081bc69505f5cd376b6737d32876d157d8613c35fd23c87e7aa', '02eb60cbbe279ade9e199d5a1ba9aab68421b17204cafe3b533352fa4a67dba4', 'c5a6d8d4ce29856e30a84f5eb774b4f05e54d8f8418bcfb56c3b67c59ad251f2', 'c6fb126d1b17c17bab8e92024c1ea5d27032f8b8ed95daccfb5ce11c3f465c78', '0ec2481241ffbce4d79e9539b7bc050fd111671224fede802c56761b98d4cba4', 'b5ba55945adb9bf6d06638dfad1eb861f615d64b3a48b1f75071db3953eeafcb', '74d40c9e1f0bafa6c55a71c25bf190ee570014e44f479da0ae93de9852f4b41c', '16448cc6712cfce5d9e38c7559b63fbbce634af4fe5cf9d247df68ca0b3d0aa5', '1b4a7333753b1bba0196e9cc6bc8240b82238e969ea86553519184f7e6f8347d', '8eeb88d96ab56d2c3dac28b719503bc02af1a405ac7efb85ad836066fc7c72a3', 'aa6b9bf8f3bf3657eeda5942e73eebfbcd0ba59548526b47d4792ab9f9a87ace', 'fead0703eb004626c09220a2e8679f1ef411855e321fdc102ca53cc92040e684', 'c231b1283826c3e762e3f141fc1d89b3ca7a45bcb3f775e206aad91db17ead9f', '56da7897d5929289348b956cfcff95464fa506f94da034231d2cbbb0e1872da6', '71b53c2ea2274eefdd6512227568c777e5176c4dd21c32d1523173fbcbe7be76', '1540d3a1070214b2db4525d724adc7ba62ca601a35ca6c7be9b5e5ce47dfb7a8', 'ee0f7a0f51057a8c4a3e6741b2d522552cb9f94c0559cf0d8f7b65ab48f15346', '19b20e5057588bfe853260d9d6519a34cf13725ca4cee4f479662e919179ad01', '640b537a9711de004f237bd0faf4ef12e645ab0eba5d6c17deae8a2fbbedbb48', '70e3e1572ee5f4e2ba8cf998505400807a0deaf43b3704dbbf84f2067f6e83e8', 'a42e50cd58db223a726bb5dc5d8773c5106b8a87793479125728cc96da1e2dc3', 'c7806a59ec77984dffd890b3520c97d3df3f1297c826587616430bb4df1bae97', '29c164642107879589fd503e7eb1f380807d20dbf1ca9637c3b3d1471999e848', 'd57fe13b4e038769aa2e087397b727f8a46d240d8238ba9f12f3bc813d11d743', 'f6afb4b615527c2120f13f3914e667b0b965ca0b19ec7cf74ec1803dc5168096', 'e8106e94ee4632669a50921e1ad1e55d78144a8274ae4481980f559d7cb301e8', '94e4f0ce17fdee513b31ff97bf6d3ee56c3591fb243c8df37387dfbd2b5b457a', '77ea09b18fcbe4157c8503c63054c4ab0e6504f9fb3be1b426c37fa13d1353bf', '58affe60d38912f286e35a4ea9e869eea5e6f4e0bebf9af08e176df84d5ff064', '47dc679ef84aff0d7c6eefb9466d535b572500e9c3d8c7a85059f7dd18820528', 'cc3f494bad27c10028987fac2686744cb2554099fe102d2fac9ad6c5170136c4', '236079a62e3a28429055a46b6f920116b487371406a5f0ab79c9df587f4e1dc2', 'd4c8cb84f061faead69262bb7bc369e82d2eaf2730d9ec8c6060f73a94bb2c5a')

def event_hash(event):
    event=dict(event)
    if type(event.get('spot')) not in (int,float):raise ValueError('invalid spot')
    event['spot']=float(event['spot'])
    return hashlib.sha256(json.dumps(event,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()

def frozen_records(state):
    records=state.get('records',[])
    detail=dict(expected_count=EXPECTED_COUNT,record_count=len(records))
    if digest(state['events'])!=EXPECTED_DATASET:return None,dict(detail,status='FROZEN_DATASET_CHANGED')
    if len(records)!=EXPECTED_COUNT:return None,dict(detail,status='FROZEN_RECORD_COUNT_MISMATCH')
    groups=[r['event'] for r in records]
    for i,(event,expected) in enumerate(zip(groups,EXPECTED_EVENT_HASHES)):
        try: actual=event_hash(event)
        except (ValueError,TypeError,KeyError,OverflowError):return None,dict(detail,status='FROZEN_EVENT_INVALID',mismatch_offset=i)
        if actual!=expected:return None,dict(detail,status='FROZEN_EVENT_MANIFEST_MISMATCH',mismatch_offset=i,actual_event=event,expected_event_hash=expected,actual_event_hash=actual)
    return groups,None


def aggregate(bars,t,n):
    groups={}
    for ts,ohlc in bars:
        if ts+timedelta(minutes=1)>t: break
        start=ts.replace(minute=ts.minute-ts.minute%n)
        groups.setdefault(start,[]).append((ts,ohlc))
    return [(v[0][1][0],max(b[1][1] for b in v),min(b[1][2] for b in v),v[-1][1][3]) for k,v in sorted(groups.items()) if len(v)==n and k+timedelta(minutes=n)<=t]

def index_context(bars,t,side):
    direction=1 if side=='CE' else -1 if side=='PE' else 0
    if not direction: raise ValueError('invalid side')
    out={}
    for n in (5,15):
        a=aggregate(bars,t,n); xs=[b[3] for b in a]
        if len(xs)<6:return {'status':'INDEX_WARMUP_MISSING'}
        prior=a[-6:-1]; hi=max(b[1] for b in prior); lo=min(b[2] for b in prior)
        movement=sum(abs(y-x) for x,y in zip(xs[-6:-1],xs[-5:]))
        efficiency=abs(xs[-1]-xs[-6])/movement if movement else 0
        out[str(n)]={'aligned':direction*(ema(xs,3)-ema(xs,5))>0 and direction*(xs[-1]-ema(xs,5))>0,'efficiency':efficiency,'support':lo,'resistance':hi,'breakout':xs[-1]>hi if direction==1 else xs[-1]<lo}
    return {'status':'OK','frames':out,'aligned':all(v['aligned'] for v in out.values()),'trending':all(v['efficiency']>=.4 for v in out.values()),'breakout':out['5']['breakout']}

async def prior_session(archive, day):
    # Nearest archived earlier session within 10 calendar days; never use future data.
    for delta in range(1,11):
        d=day-timedelta(days=delta)
        payload=await archive.load(KEY,d)
        if payload is None: continue
        rows=index_rows(payload)
        if rows is None: return [], {'status':'PRIOR_SCHEMA_BLOCKED','day':str(d)}
        bars,q=quality(rows,d)
        if not q['full_session']: return [], {'status':'PRIOR_QUALITY_BLOCKED','day':str(d)}
        return bars, {'status':'OK','day':str(d),'minutes':len(bars),'calendar_gap':delta}
    return [], {'status':'PRIOR_ARCHIVE_MISSING'}

def experiment(signal,contract,rows,index_bars,settings,prior,prior_info):
    t=stamp(signal['timestamp']).astimezone(IST)
    bars,q=quality(rows,t.date())
    confirmed=confirmation(bars,t) if q['full_session'] else None
    ts=t if signal['side']=='CE' else confirmed
    out={}
    for mode,history in [('same_session',index_bars),('multi_session',prior+index_bars)]:
        c=index_context(history,ts,signal['side']) if ts else {'status':'NO_PREMIUM_CONFIRMATION'}
        ok=bool(ts and c.get('aligned') and c.get('trending') and (signal['side']=='PE' or c.get('breakout')))
        for stop in ('dynamic','5','6','7','8'):
            name=mode+'_'+stop
            if mode=='multi_session' and prior_info['status']!='OK': out[name]={'status':prior_info['status']}; continue
            if not ok: out[name]={'status':c['status'] if c['status']!='OK' else 'FILTER_NOT_MET'}; continue
            cfg={**settings,'trailing':False}
            if stop!='dynamic': cfg.update(minimum=int(stop),maximum=int(stop))
            out[name]=evaluate({**signal,'timestamp':ts.isoformat()},contract,rows,**cfg)
    return out,index_context(prior+index_bars,t,signal['side'])

def index_rows(archive):
    if not isinstance(archive,dict) or not isinstance(archive.get('1'),list):
        return None
    rows=[]
    for row in archive['1']:
        if isinstance(row,dict):
            fields=('timestamp','open','high','low','close')
            if not all(k in row for k in fields): return None
            rows.append([row[k] for k in fields])
        elif isinstance(row,(list,tuple)) and len(row)>=5:
            rows.append(row)
        else: return None
    return rows

async def audit_one(store,remote,index_archive,fetch,job_id,offset):
    stage='initialization'
    try:
        stage='load_frozen_job'
        state=await store.load(job_id)
        if not state or 'events' not in state:return dict(SAFETY,status='FROZEN_JOB_REQUIRED')
        stage='verify_manifest'
        records=state['records']; groups,error=frozen_records(state)
        if error:return dict(SAFETY,**error)
        if offset>=len(records):return dict(SAFETY,status='OFFSET_EXHAUSTED')
        stage='event_timestamp'
        record=records[offset]; event=record['event']; day=stamp(event['timestamp']).astimezone(IST).date()
        stage='split_dates'
        days=sorted({stamp(g['timestamp']).astimezone(IST).date() for g in groups}); cutoff=days[max(1,int(len(days)*.7))] if len(days)>1 else None
        stage='load_index_archive'
        archive=await index_archive.load(KEY,day)
        if not archive:return dict(SAFETY,status='INDEX_ARCHIVE_MISSING')
        stage='index_quality'
        rows=index_rows(archive)
        if rows is None:return dict(SAFETY,status='INDEX_ARCHIVE_SCHEMA_BLOCKED',stage=stage,offset=offset)
        bars,q=quality(rows,day)
        if not q['full_session']:return dict(SAFETY,status='INDEX_QUALITY_BLOCKED',stage=stage,offset=offset,quality=q)
        stage='prior_session'
        prior,prior_info=await prior_session(index_archive,day)
        stage='fetch_contracts'
        response=await fetch('/v2/expired-instruments/option/contract',{'instrument_key':KEY,'expiry_date':record['expiry']}); contracts=response.get('data') or []; results=[]
        for item in record['results']:
            key=item.get('contract')
            if not key:continue
            matches=[c for c in contracts if c.get('instrument_key')==key]
            if len(matches)!=1:return dict(SAFETY,status='CONTRACT_UNVERIFIED')
            stage='load_premium_archive'
            rows=await remote.load(key,day)
            if rows is None:return dict(SAFETY,status='PREMIUM_ARCHIVE_MISSING')
            stage='evaluate_variants'
            variants,ctx=experiment({**event,'expiry':record['expiry']},matches[0],rows,bars,state['settings'],prior,prior_info)
            results.append(dict(moneyness=item['moneyness'],contract=key,variants=variants))
        stage='assemble_result'
        return dict(SAFETY,status='RESEARCH_BATCH',offset=offset,next_offset=offset+1,processed=len(records),dataset_hash=digest(state['events']),event=event,results=results,prior_session=prior_info,multi_session_context=index_context(prior+bars,stamp(event['timestamp']).astimezone(IST),event['side']) if prior else None,index_context=index_context(bars,stamp(event['timestamp']).astimezone(IST),event['side']),split='later' if cutoff and day>=cutoff else 'earlier',split_cutoff=str(cutoff),historical_listing_verified=False,lot_size_source='broker metadata, independently unverified')
    except Exception as exc:
        return dict(SAFETY,status='RETRY_REQUIRED',stage=stage,error_type=type(exc).__name__,offset=offset)
