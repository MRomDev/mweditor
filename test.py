from es2reader import ES2Reader

from element_grouper import ElementGrouper

grouper = ElementGrouper()


reader = ES2Reader()

parsedData = reader.read_file("carparts.txt")

#parsedData['OrderYP118']['value'] = [
#    "int(1)", "int(2)", "int(3)", "int(4)", "int(5)", "int(6)", "int(7)", "int(8)", "int(9)",
#    "int(10)", "int(11)", "int(12)", "int(13)", "int(14)", "int(15)", "int(16)", "int(17)", "int(18)", "int(19)",
#    "int(20)", "int(21)", "int(22)", "int(23)", "int(24)", "int(25)", "int(26)", "int(27)", "int(28)", "int(29)",
#    "int(30)", "int(31)", "int(32)", "int(33)", "int(34)", "int(35)", "int(36)", "int(37)", "int(38)", "int(39)",
#    "int(40)", "int(41)", "int(42)", "int(43)", "int(44)", "int(45)", "int(46)", "int(47)", "int(48)", "int(49)",
#    "int(50)", "int(51)", "int(52)", "int(53)", "int(54)", "int(55)", "int(56)", "int(57)", "int(58)", "int(59)",
#    "int(60)", "int(61)", "int(62)", "int(63)", "int(64)", "int(65)", "int(66)", "int(67)", "int(68)", "int(69)",
#    "int(70)", "int(71)", "int(72)", "int(73)", "int(74)", "int(75)", "int(76)", "int(77)", "int(78)", "int(79)",
#    "int(80)", "int(81)", "int(82)", "int(83)", "int(84)", "int(85)", "int(86)", "int(87)", "int(88)", "int(89)",
#    "int(90)", "int(91)", "int(92)", "int(93)", "int(94)", "int(95)", "int(96)", "int(97)", "int(98)", "int(99)",
#    "int(100)", "int(101)", "int(102)", "int(103)", "int(104)", "int(105)", "int(106)", "int(107)", "int(108)", "int(109)",
#    "int(110)", "int(111)", "int(112)", "int(113)", "int(114)", "int(115)", "int(116)", "int(117)", "int(118)"
#]

parsedData['RIM14STEELa0']['value'] = int(1)
parsedData['RIM14STEELa01POS'] = {
    "value": [(-1549.8983154296875, 3.3165903091430664, 1189.742919921875), (0.027161577716469765, -0.26678958535194397, 0.016076957806944847, 0.9632378220558167), (1.0, 1.0, 1.0), 'PART'],
    "type": "TRANSFORM"
}
parsedData['RIM14STEELa01BLT'] = {
    "value": ["int(0)","int(0)","int(0)","int(0)"],
    "type": "LIST"
}
parsedData['RIM14STEELa01TGH'] = {
    "value": float(0),
    "type": "FLOAT"
}
parsedData['RIM14STEELa01WEA'] = {
    "value": float(0),
    "type": "FLOAT"
}
parsedData['RIM14STEELa01TS'] = {
    "value": int(0),
    "type": "INT"
}
parsedData['RIM14STEELa01TT'] = {
    "value": int(0),
    "type": "INT"
}
parsedData['RIM14STEELa01AID'] = {
    "value": int(0),
    "type": "INT"
}
parsedData['RIM14STEELa01PC'] = {
    "value": (0.9647058844566345, 0.9647058844566345, 0.9647058844566345, 1.0),
    "type": "COLOR"
}
parsedData['RIM14STEELa01PT'] = {
    "value": int(0),
    "type": "INT"
}
#print(parsedData)

#print("=== Згруповані елементи ===")
#for group_name, elements in grouped.items():
#    print(f"\nГрупа '{group_name}':")
#    for elem_name, elem_data in elements.items():
#        print(f"  {elem_name}: {elem_data}")

#print("\n\n=== Незгруповані елементи ===")
#for elem_name, elem_data in ungrouped.items():
#    print(f"{elem_name}: {elem_data}")

reader.save_file(parsedData, "carparts.txt")



#print(parsedData)

