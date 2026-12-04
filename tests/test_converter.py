from core.converter import old_to_new, new_to_old, cyrillic_to_new
from core.detector import detect_script

def test_old_to_new_special_letters():
    assert old_to_new("Oʻzbekiston, Gʻalaba, Shahar, Choy") == "Özbekiston, Ğalaba, Şahar, Çoy"

def test_new_to_old_special_letters():
    assert new_to_old("Özbekiston, Ğalaba, Şahar, Çoy") == "Oʻzbekiston, Gʻalaba, Shahar, Choy"

def test_cyrillic_to_new_basic():
    assert cyrillic_to_new("Ғалаба, Ўзбекистон, Шаҳар") == "Ğalaba, Özbekiston, Şahar"

def test_detector():
    assert detect_script("Ўзбекистон") == "cyrillic"
    assert detect_script("Özbekiston") == "new_latin"
    assert detect_script("Oʻzbekiston") == "old_latin"
    assert detect_script("Salom dunyo") == "ambiguous"

def test_new_to_old_all_caps():
    assert new_to_old("ŞAHAR ÇOY ÖZBEK ĞALABA") == "SHAHAR CHOY OʻZBEK GʻALABA"

def test_old_to_new_all_caps():
    assert old_to_new("SHAHAR CHOY OʻZBEK GʻALABA") == "ŞAHAR ÇOY ÖZBEK ĞALABA"

def test_all_caps_round_trip():
    text = "ŞAHAR ÇOY ÖZBEK ĞALABA"
    assert old_to_new(new_to_old(text)) == text

def test_cyrillic_all_caps_keeps_multi_letter_output_uppercase():
    assert cyrillic_to_new("ЯХШИ ЮЛДУЗ ЕР ЁЗ") == "YAXŞI YULDUZ YER YOZ"

def test_cyrillic_title_case_stays_title_case():
    assert cyrillic_to_new("Яхши Юлдуз Ёз Европа Центр") == "Yaxşi Yulduz Yoz Yevropa Tsentr"

def test_cyrillic_hard_sign_same_in_upper_and_lower_case():
    assert cyrillic_to_new("МАЪНО").lower() == cyrillic_to_new("маъно")
    assert cyrillic_to_new("МАЪНО") != "MANO"
