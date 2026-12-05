import QtQuick
import QtQuick.Controls

Rectangle {
    id: panel
    readonly property var wifi: typeof wifiBridge === "undefined" ? null : wifiBridge
    signal ledRequested()
    property bool opened: false
    property string selectedKey: ""
    property string selectedSsid: ""
    property string selectedInterface: ""
    property bool confirmConnect: false
    readonly property var selected: {
        if(!panel.wifi) return null
        for(var i=0;i<panel.wifi.items.length;++i) if(panel.wifi.items[i].key===panel.selectedKey) return panel.wifi.items[i]
        return null
    }
    function resetSelection() { selectedKey="";selectedSsid="";selectedInterface="";password.clear();showPassword.checked=false;confirmConnect=false;keyboard.opened=false }
    function open() { resetSelection();opened=true;if(panel.wifi)panel.wifi.open() }
    function choose(row) { resetSelection();selectedKey=row.key;selectedSsid=row.ssid;selectedInterface=panel.wifi.interface }
    anchors.fill:parent;visible:opened;color:"#111922"
    MouseArea {anchors.fill:parent}
    Connections {
        target:panel.wifi
        function onChanged() {
            if(panel.selectedKey!=="" && (!panel.selected || panel.selected.ssid!==panel.selectedSsid || panel.wifi.interface!==panel.selectedInterface)) panel.resetSelection()
        }
    }
    Timer { interval:15000;repeat:true;running:panel.opened && panel.wifi!==null && !panel.wifi.busy && !keyboard.opened && !panel.confirmConnect;onTriggered:panel.wifi.refresh(false) }
    component Action: Button {
        id:button
        property bool accent:false
        focusPolicy:Qt.NoFocus;font.pixelSize:22
        contentItem:Text {
            text:button.text;font:button.font;textFormat:Text.PlainText;wrapMode:Text.Wrap
            color:button.accent?"#102521":"#edf2f5"
            horizontalAlignment:Text.AlignHCenter;verticalAlignment:Text.AlignVCenter
            opacity:button.enabled?1:0.4
        }
        background:Rectangle {radius:12;color:button.down?"#63bfa7":button.accent?"#a3e4ca":"#283744"}
    }
    Text {x:32;y:24;text:"Settings · WLAN / Wi-Fi";color:"#f3ddb1";font.pixelSize:30;font.bold:true}
    Action {
        x:1008;y:16;width:240;height:60;text:"Back to Radio";enabled:panel.wifi!==null && !panel.wifi.busy
        onClicked:{panel.resetSelection();panel.opened=false}
    }
    Action {x:744;y:16;width:240;height:60;text:"LED light…";enabled:!panel.wifi || !panel.wifi.busy;onClicked:{panel.resetSelection();panel.opened=false;panel.ledRequested()}}
    Text {x:32;y:94;text:"Wi-Fi adapter";color:"#aabcc9";font.pixelSize:18}
    ComboBox {
        x:32;y:124;width:300;height:56
        model:panel.wifi?panel.wifi.interfaces:[]
        enabled:panel.wifi!==null && !panel.wifi.busy
        currentIndex:panel.wifi?panel.wifi.interfaces.indexOf(panel.wifi.interface):-1
        onActivated:{panel.resetSelection();panel.wifi.selectInterface(currentText)}
        font.pixelSize:23
    }
    Action {x:352;y:124;width:232;height:56;text:"Scan networks";enabled:panel.wifi!==null && !panel.wifi.busy;onClicked:{keyboard.opened=false;panel.wifi.refresh(true)}}
    Action {x:600;y:124;width:232;height:56;text:"Enable Wi-Fi";visible:panel.wifi!==null && !panel.wifi.radioEnabled;enabled:panel.wifi!==null && !panel.wifi.busy && panel.wifi.hardwareEnabled;onClicked:panel.wifi.enableRadio()}
    Text {
        x:856;y:94;width:392;height:114
        text:panel.wifi?(panel.wifi.state+(panel.wifi.network?" · "+panel.wifi.network:"")
             +(panel.wifi.address?"\nIP: "+panel.wifi.address:"")+"\nSystem: "+panel.wifi.internet):"Wi-Fi unavailable"
        textFormat:Text.PlainText;wrapMode:Text.WordWrap;elide:Text.ElideRight;maximumLineCount:4;color:"#a3e4ca";font.pixelSize:18
    }
    ListView {
        id:networks
        x:32;y:224;width:720;height:460;clip:true;spacing:10;visible:!keyboard.opened
        model:panel.wifi?panel.wifi.items:[]
        delegate:Rectangle {
            required property var modelData
            width:networks.width;height:100;radius:12;color:"#1c2934"
            border.color:panel.selectedKey===modelData.key?"#a3e4ca":"#405562";border.width:panel.selectedKey===modelData.key?2:1
            Text {x:16;y:12;width:parent.width-32;height:32;text:modelData.name+(modelData.active?" · connected":"");textFormat:Text.PlainText;color:"#edf2f5";font.pixelSize:24;elide:Text.ElideRight}
            Text {x:16;y:52;width:parent.width-32;height:40;text:modelData.signal+"% · "+modelData.security+"\n"+modelData.key;textFormat:Text.PlainText;color:"#aabcc9";font.pixelSize:16;elide:Text.ElideRight}
            MouseArea {anchors.fill:parent;enabled:panel.wifi!==null && !panel.wifi.busy;onClicked:panel.choose(modelData)}
        }
        ScrollBar.vertical:ScrollBar {}
    }
    Text {x:48;y:250;width:680;visible:!keyboard.opened && networks.count===0 && panel.wifi!==null && !panel.wifi.busy;text:"No visible networks. Enable Wi-Fi if needed, then tap Scan networks.";wrapMode:Text.WordWrap;color:"#aabcc9";font.pixelSize:22}
    Text {x:784;y:224;width:464;height:54;text:panel.selected?panel.selected.name:"Select a network";textFormat:Text.PlainText;color:"#edf2f5";font.pixelSize:25;wrapMode:Text.WordWrap;maximumLineCount:2;elide:Text.ElideRight}
    Text {x:784;y:282;text:"Password · blank uses a saved connection";color:"#aabcc9";font.pixelSize:17}
    TextField {
        id:password;objectName:"wifiPassword"
        x:784;y:310;width:464;height:50;font.pixelSize:24;color:"#edf2f5";maximumLength:64
        enabled:panel.wifi!==null && !panel.wifi.busy && panel.selected!==null && panel.selected.supported && panel.selected.key_mgmt!==""
        echoMode:showPassword.checked?TextInput.Normal:TextInput.Password
        inputMethodHints:Qt.ImhSensitiveData|Qt.ImhNoPredictiveText|Qt.ImhNoAutoUppercase
        background:Rectangle {radius:10;color:"#253640";border.width:2;border.color:password.activeFocus?"#a3e4ca":"#405562"}
        onActiveFocusChanged:if(activeFocus && enabled){keyboardEditor.setTarget(password);keyboard.opened=true}
        onAccepted:keyboard.opened=false
        TapHandler {onTapped:if(password.enabled){password.forceActiveFocus();keyboardEditor.setTarget(password);keyboard.opened=true}}
    }
    CheckBox {id:showPassword;x:784;y:376;width:464;height:44;text:"Show password";font.pixelSize:21;focusPolicy:Qt.NoFocus;visible:!keyboard.opened;enabled:password.enabled}
    Text {x:784;y:436;width:464;height:142;text:panel.wifi?panel.wifi.message:"Wi-Fi unavailable";textFormat:Text.PlainText;wrapMode:Text.WordWrap;color:"#a3e4ca";font.pixelSize:20;visible:!keyboard.opened}
    Action {x:784;y:604;width:464;height:72;text:panel.wifi && panel.wifi.busy?"Please wait…":"Connect…";accent:true;visible:!keyboard.opened;enabled:panel.wifi!==null && !panel.wifi.busy && panel.selected!==null && panel.selected.supported;onClicked:panel.confirmConnect=true}
    Rectangle {
        anchors.fill:parent;z:20;visible:panel.confirmConnect;color:"#bb000000"
        MouseArea {anchors.fill:parent}
        Rectangle {
            anchors.centerIn:parent;width:840;height:356;radius:18;color:"#1c2934";border.color:"#405562"
            Text {x:28;y:28;width:784;height:180;text:"Connect to “"+(panel.selected?panel.selected.name:"")+"”?\n\nSwitching Wi-Fi can interrupt Internet playback and disconnect SSH/VNC."
                +(panel.selected && panel.selected.key_mgmt===""?"\nThis network is unencrypted.":"");textFormat:Text.PlainText;wrapMode:Text.WordWrap;color:"#edf2f5";font.pixelSize:24}
            Action {x:28;y:240;width:360;height:80;text:"Cancel";onClicked:panel.confirmConnect=false}
            Action {x:452;y:240;width:360;height:80;text:"Connect";accent:true;enabled:panel.wifi!==null && panel.selected!==null;onClicked:{panel.confirmConnect=false;panel.wifi.connectNetwork(panel.selected.key,panel.selected.ssid,password.text);password.clear();showPassword.checked=false}}
        }
    }
    KeyboardPanel {id:keyboard;x:16;y:360;width:1248;editor:keyboardEditor;z:30}
}
