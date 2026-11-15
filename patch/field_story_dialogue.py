from __future__ import annotations


# Complete records used immediately after the translated opening. Replacing the
# speaker tag and dialogue together preserves all event and portrait controls.
FIELD_STORY_RECORD_MAP = [
    (
        "/m0[마르자나 ]/m1/n이제 곧 카디스입니다.",
        "/m0Marzana/m1/nCardis is just ahead.",
        "Field record 01",
    ),
    (
        "/m0[발라]/m1/n이대로 정면으로 공격하는 것은 자살행위나 다름이 없습니다.",
        "/m0Bala/m1/nA frontal attack would be suicide.",
        "Field record 02",
    ),
    (
        "/m0[살라딘]/m1/n이 근처일 텐데/d2./d2./d2./d2./d2./n자, 나를 따라오도록!",
        "/m0Saladin/m1/nIt is nearby/d2./d2./d2./d2./d2./nNow, follow me!",
        "Field record 03",
    ),
    (
        "/m0[무카파]/m1/n이곳은...",
        "/m0Mukafa/m1/nHere...",
        "Field record 04",
    ),
    (
        "/m0[살라딘]/m1/n모두들 나를 따라 차례로 들어오도록!",
        "/m0Saladin/m1/nFollow me, one at a time!",
        "Field record 05",
    ),
    (
        "/m0[마르자나 ]/m1/n설마... 이곳이 카디스요새로 통하는 것입니까?",
        "/m0Marzana/m1/nDoes this lead to Cardis Fortress?",
        "Field record 06",
    ),
    (
        "/m0[발라]/m1/n카디스요새에 이런 통로가 있다는 이야기는 못 들었었는데...",
        "/m0Bala/m1/nI never heard of a passage in Cardis Fortress...",
        "Field record 07",
    ),
    (
        "/m0[살라딘]/m1/n아무도 모르니까 비밀통로 아닌가./n나를 못 믿겠다는 건가?",
        "/m0Saladin/m1/nThat is why it is secret./nYou do not trust me?",
        "Field record 08",
    ),
    (
        "/m0[발라]/m1/n아닙니다. 너무 뜻밖이어서.../n대장이 이런 곳의 통로를 알고 있을 줄이야...",
        "/m0Bala/m1/nNo. It was unexpected.../nI never thought you knew this passage...",
        "Field record 09",
    ),
    (
        "/m0[살라딘]/m1/n후후후... 누구에게나 비장의 무기는 하나쯤 있는 법이야./n모두들 서두르자고!",
        "/m0Saladin/m1/nHeh heh... Everyone has a secret weapon./nEveryone, hurry!",
        "Field record 10",
    ),

    # Disc 0 tutorial introduction in Flds member 0011.flg.
    (
        "/m0[기파랑]/m1/n어디보자....생각보다 몸이 왜소하군.",
        "/m0Gipayrang/m1/nHmm... Smaller than I expected.",
        "Tutorial intro 01",
    ),
    (
        "/m0[살라딘]/m1/n.....",
        "/m0Saladin/m1/n.....",
        "Tutorial intro 02",
    ),
    (
        "/m0[기파랑]/m1/n투르에서 살아가려면 앞으로 피땀좀 흘려야 겠는걸.",
        "/m0Gipayrang/m1/nLife in Tour will take sweat and blood.",
        "Tutorial intro 03",
    ),
    (
        "/m0[살라딘]/m1/n난 강해지고 싶어./n어떤 훈련이라도 견뎌 낼테야!",
        "/m0Saladin/m1/nI want to be strong./nI can take any training!",
        "Tutorial intro 04",
    ),
    (
        "/m0[기파랑]/m1/n좋아! 마음가짐이 됐군./n그럼 바로 시작하자고.",
        "/m0Gipayrang/m1/nGood! You are ready./nThen let us begin.",
        "Tutorial intro 05",
    ),
    (
        "/m0[살라딘]/m1/n어떤....훈련이지?",
        "/m0Saladin/m1/nWhat training?",
        "Tutorial intro 06",
    ),
    (
        "/m0[기파랑]/m1/n왜...그런걸 물어보지?/n겁이 나나?",
        "/m0Gipayrang/m1/nWhy ask?/nAre you afraid?",
        "Tutorial intro 07",
    ),
    (
        "/m0[살라딘]/m1/n아니야....난... 그냥....",
        "/m0Saladin/m1/nNo... I just...",
        "Tutorial intro 08",
    ),
    (
        "/m0[기파랑]/m1/n하하하하....하지만 조금은 각오하는게 좋을거야./n자 일단 다른곳으로 가자!",
        "/m0Gipayrang/m1/nHa ha... Better prepare yourself./nFirst, let us go elsewhere!",
        "Tutorial intro 09",
    ),
    (
        "/m0[살라딘]/m1/n어디로 가는데?",
        "/m0Saladin/m1/nWhere to?",
        "Tutorial intro 10",
    ),
    (
        "/m0[기파랑]/m1/n무영릉!!....이라는 곳이지.",
        "/m0Gipayrang/m1/nThe Shadowless Tomb.",
        "Tutorial intro 11",
    ),
    (
        "/m0[살라딘]/m1/n무영릉?",
        "/m0Saladin/m1/nTomb?",
        "Tutorial intro 12",
    ),
    (
        "/m0[기파랑]/m1/n한제국에 있는 건데 몬스터들도 있고, 보물도 있고....하여튼 훈련하기에는 최고의 장소지./n좀 위험하기는 하지만 말이야.",
        "/m0Gipayrang/m1/nIt is in Han, with monsters and treasure./nPerfect for training, though dangerous.",
        "Tutorial intro 13",
    ),
    (
        "/m0[살라딘]/m1/n그래?",
        "/m0Saladin/m1/nYeah?",
        "Tutorial intro 14",
    ),
    (
        "/m0[기파랑]/m1/n하지만 그곳은 내려가도 내려가도 끝이 없단 말이야. 까딱하단 길을 잃을 수 도 있으니까 조심하라구.",
        "/m0Gipayrang/m1/nIt seems endless. Stay alert,/nor you may lose your way.",
        "Tutorial intro 15",
    ),
    (
        "/m0[살라딘]/m1/n으...응..../n아! 그리고 죤도 데리고 가도 되지?",
        "/m0Saladin/m1/nO-okay.../nCan John come too?",
        "Tutorial intro 16",
    ),
    (
        "/m0[기파랑]/m1/n죤? 이 꼬마 도룡룡 말하는 건가?/n뭐 나쁘지는 않겠지. 여차하면 비상 식량으로도 쓸수 있고 말이야.",
        "/m0Gipayrang/m1/nJohn? This little Azi Dahaka?/nFine. It could be emergency food.",
        "Tutorial intro 17",
    ),
    (
        "/m0[새끼 아지다하카]/m1/n꾸꾸-꾸에-",
        "/m0Baby Azi/m1/nKuku-kue!",
        "Tutorial intro 18",
    ),
    (
        "/m0[살라딘]/m1/n아..안돼!! 얘는 내 친구야!",
        "/m0Saladin/m1/nN-no! He is my friend!",
        "Tutorial intro 19",
    ),
    (
        "/m0[기파랑]/m1/n농담이야 농담. 여하튼 가보자구./n너를 꼭 투르 최고의 용사로 키워 주겠어.",
        "/m0Gipayrang/m1/nJust joking. Let us go./nI will make you Tour's finest warrior.",
        "Tutorial intro 20",
    ),

    # Shiban Fortress shops in Flds member 0138.flg.
    (
        "/m0[무기상점주인]/m1/n 어서오세요./n 어떤 무기가 필요하십니끼?",
        "/m0Weapon Seller/m1/nWelcome./nWhat weapon do you need?",
        "Shop weapon 01",
    ),
    (
        "/m0[무기상점주인]/m1/n 최신 잘나가는 물건들도 많으니 천천히 살펴보세요.",
        "/m0Weapon Seller/m1/nTake your time. We have the latest gear.",
        "Shop weapon 02",
    ),
    (
        "/m0[무기상점주인]/m1/n 감사합니다. /n 저희 가게는 언제나 최신 제품들을 구비해놓고 있으니 /n 자주 들려주세요",
        "/m0Weapon Seller/m1/nThank you./nWe always stock the latest gear./nCome again.",
        "Shop weapon 03",
    ),
    (
        "/m0[아이템상점주인]/m1/n 최고로 유용한 도구들로만 모았습니다. /n 한번 쭉 구경해보세요.",
        "/m0Item Seller/m1/nOnly the most useful supplies./nPlease look around.",
        "Shop item 01",
    ),
    (
        "/m0[아이템상점주인]/m1/n 탁월한 선택입니다. ",
        "/m0Item Seller/m1/nAn excellent choice.",
        "Shop item 02",
    ),
    (
        "/m0[아이템상점주인]/m1/n 다음번에는 더욱 충실한 도구들로 /n 손님들을 맞이하겠습니다.",
        "/m0Item Seller/m1/nWe will have even better supplies/nnext time.",
        "Shop item 03",
    ),
    (
        "/m0[용병길드주인]/m1/n 투르에서 용감하다는 용병들은 여기 다 모였습니다! /n 골라 잡아 보세요~",
        "/m0Guild Master/m1/nTour's bravest mercenaries are here!/nTake your pick.",
        "Shop guild 01",
    ),
    (
        "/m0[용병길드주인]/m1/n 특히나 용명한 용병이군요.",
        "/m0Guild Master/m1/nA brave recruit.",
        "Shop guild 02",
    ),
    (
        "/m0[용병길드주인]/m1/n 다음에는 더욱 풍성한 인재들이 대기하고 있을꺼예요. /n 또 와 주시겠죠?",
        "/m0Guild Master/m1/nMore talent will be waiting next time./nCome again.",
        "Shop guild 03",
    ),
    (
        "/m0[용병길드주인]/m1/n 앞에 있는 가게와는 비교도 안되는 인재들이 잔뜩!/n 둘러봐주세요~",
        "/m0Guild Master/m1/nOur talent is second to none!/nPlease look around.",
        "Shop guild 04",
    ),
    (
        "/m0[용병길드주인]/m1/n 확실히 다른 용병들이죠?",
        "/m0Guild Master/m1/nBetter, right?",
        "Shop guild 05",
    ),
    (
        "/m0[용병길드주인]/m1/n 앞으로도 계속 저희 길드를 애용해 주세요~/n 감사합니다!",
        "/m0Guild Master/m1/nPlease visit our guild again./nThank you!",
        "Shop guild 06",
    ),
    (
        "/m0[주점주인]/m1/n 타지에서 쌓인 피로는, /n 여기서 파악~ 풀어버리자구요.",
        "/m0Innkeeper/m1/nLeave the road's fatigue here./nRelax and recover.",
        "Shop inn 01",
    ),
    (
        "/m0[주점주인]/m1/n 힘내세요~",
        "/m0Innkeeper/m1/nGo!",
        "Shop inn 02",
    ),

    # Shiban Fortress townspeople and class-change guidance.
    (
        "/m0[마을여인]/m1/n 살라딘님은 너무 멋있지 않나요?",
        "/m0Townswoman/m1/nIs Saladin not wonderful?",
        "Shiban NPC 01",
    ),
    (
        "/m0[마을여인]/m1/n 비록 세상에 많이 알려지신 분은 아니지만 틀림없이 곧 이름을 높일 거에요.",
        "/m0Townswoman/m1/nHe is not famous yet,/nbut the world will know his name soon.",
        "Shiban NPC 02",
    ),
    (
        "/m0[마을여인]/m1/n 나같은 사람도 좋아하실까?",
        "/m0Townswoman/m1/nCould he ever like me?",
        "Shiban NPC 03",
    ),
    (
        "/m0[마을남자]/m1/n 전직을 해서 능력이 내려갈 수도 있다는 사실을 아나?",
        "/m0Townsman/m1/nChanging class can lower your abilities.",
        "Shiban NPC 04",
    ),
    (
        "/m0[마을남자]/m1/n 사람은 한쪽 재능을 키우면 한쪽이 죽는 법이야. 마법을 배우던 사람이 갑자기 전사가 되겠다고 하면, 고등 마법은 쓰기 힘들게 되는거지.",
        "/m0Townsman/m1/nDeveloping one talent can weaken another./nA mage who becomes a warrior may lose advanced magic.",
        "Shiban NPC 05",
    ),
    (
        "/m0[마을남자]/m1/n 이러한 사실을 모르고 나중에 후회하지 않도록 유의하게나.",
        "/m0Townsman/m1/nRemember that, or you may regret it later.",
        "Shiban NPC 06",
    ),
    (
        "/m0[마을아이]/m1/n 난 용병들은 싫어요. 너무 무섭게 생겼어요.",
        "/m0Child/m1/nI dislike mercenaries. They look scary.",
        "Shiban NPC 07",
    ),
    (
        "/m0[마을노인]/m1/n 인생에서 가장 중요한 시간이 언제라고 생각하나?",
        "/m0Elder/m1/nWhat is the most important time in life?",
        "Shiban NPC 08",
    ),
    (
        "/m0[마을노인]/m1/n 바로 오늘이야.",
        "/m0Elder/m1/nToday.",
        "Shiban NPC 09",
    ),
    (
        "/m0[마을노인]/m1/n 지금 시작하라구. 그래야 내 나이 되서 후회가 작을테니..",
        "/m0Elder/m1/nBegin now, and you will have fewer regrets at my age.",
        "Shiban NPC 10",
    ),
    (
        "/m0[살라딘]/m1/n 용병이라 해도 자신이 어떻게 성장할지에 대해선 잘 알고 있어야 해. 이렇게 시간이 있을 때 생각 좀 해 보자구..",
        "/m0Saladin/m1/nEven mercenaries must plan how they will grow./nLet us think while we have time.",
        "Shiban guide 01",
    ),
    (
        "/m0[살라딘]/m1/n 우선 우리 시반 슈미터라면 모두 '슈미터 1레벨'과 '쌍검술 1레벨'을 습득하고 있지. 여기서 방어력 강한 직업인 '에스코트'가 되려면, 쌍검술을 더욱 발전시켜/n 쌍검술 2레벨을 습득해야만 하지.",
        "/m0Saladin/m1/nEvery Shiban begins with Schmitter Lv1 and Dual Lv1./nTo become an Escort, raise Dual to Lv2.",
        "Shiban guide 02",
    ),
    (
        "/m0[살라딘]/m1/n만약 좀 더 활동성 있는 '사막 레인저'가 되고 싶다면, 여기서 'DEX 1레벨'을 확보해야 하는거야.어때 감이 좀 오나? 더 자세한 건 여기 가이드에게 들어보자구.",
        "/m0Saladin/m1/nFor Desert Ranger, learn DEX Lv1./nUnderstand? The guide can explain more.",
        "Shiban guide 03",
    ),
    (
        "/m0[가이드]/m1/n나 같은 가이드는 우리 투르 어딜 가도 볼 수 있으니 궁금한 것이 있으면 그들에게도 물어보라구./n 우선 항상 자신이 습득하고 있는 어빌리티를 잘 확인해 보라구.",
        "/m0Guide/m1/nGuides are found throughout Tour./nAsk us questions and check your learned abilities often.",
        "Shiban guide 04",
    ),
    (
        "/m0[가이드]/m1/n경험을 쌓다 보면, 새로운 어빌리티와 더불어 기존 어빌리티가 발전하게 되지. 바로 이때 전직이 가능한거야. 바라문같은 고급 마법사도 사실 이렇게 무슬림부터 꾸준히 자신을 전직시켜 나간 사람들이지.",
        "/m0Guide/m1/nExperience improves abilities and unlocks classes./nEven a Baramun advances step by step from Muslim.",
        "Shiban guide 05",
    ),
    (
        "/m0[가이드]/m1/n다만, 어떤 어빌리티가 필수 어빌리티인지를 빨리 파악해서 그에 맞는 능력만 터득함으로써 남들 보다 더욱 빠른 전직을 이룰 수도 있어. ",
        "/m0Guide/m1/nLearn which abilities are required./nFocusing on them unlocks classes sooner.",
        "Shiban guide 06",
    ),
    (
        "/m0[가이드2]/m1/n노파심에서 하는 이야기이지만, 세상을 살아가는데는 꼭 높은 직업에 위치하는 것만이 중요한 것은 아니야.",
        "/m0Guide 2/m1/nA high-level class is not everything in life.",
        "Shiban guide 07",
    ),
    (
        "/m0[가이드2]/m1/n이 넓은 세상에 필요한 어빌리티는 정말 무한히 많다고.. 그러니 다양한 직업을 경험하면서 자기에게 필요한 어빌리티를 획득하는 것도 나쁘다고 할 수는 없어.",
        "/m0Guide 2/m1/nThe world rewards many abilities./nTrying varied classes can give you what you need.",
        "Shiban guide 08",
    ),
    (
        "/m0[가이드2]/m1/n오로지 빨리 강한 인재로 크기 위해 필수 어빌리티만을 좇아 클 필요가 있을 뿐이지. 다양한 자기 자신의 능력을 시험하고 싶다면 많은 직업을 경험하는 것도 나쁘지 않지.",
        "/m0Guide 2/m1/nFocus on requirements to grow strong quickly,/nor try many classes to explore your potential.",
        "Shiban guide 09",
    ),
    (
        "/m0[이상한남자]/m1/n무영릉에 가본적이 있나?",
        "/m0Strange Man/m1/nBeen to the Tomb?",
        "Shiban tomb lore 01",
    ),
    (
        "/m0[이상한 남자]/m1/n한제국의 왕 '국'이 만들었다고 해.",
        "/m0Strange Man/m1/nKing Guk of Han built it.",
        "Shiban tomb lore 02",
    ),
    (
        "/m0[이상한 남자]/m1/n제일 깊은 곳에는 무영릉의 수호신이 잠들어있다고 하더군.",
        "/m0Strange Man/m1/nIts guardian sleeps on the deepest floor.",
        "Shiban tomb lore 03",
    ),
]

from catalogue_loader import load_group
FIELD_STORY_RECORD_MAP = load_group("field")
