import QtQuick
import QtQuick.Controls

Rectangle {
    id: panel
    readonly property var light: typeof ledBridge === "undefined" ? null : ledBridge
    property bool opened: false
    property string selectedMode: "music"
    property string selectedColour: "#00ff80"
    function open() {
        if(light) {
            selectedMode=light.mode==="steady"?"steady":"music"
            selectedColour=light.colour
            brightness.value=light.brightness
            sensitivity.value=light.gain
        }
        opened=true
    }
    anchors.fill:parent; visible:opened; color:"#111922"
    MouseArea {anchors.fill:parent}
    component Action: Button {
        id:button
        property bool accent:false
        focusPolicy:Qt.NoFocus; font.pixelSize:24
        contentItem:Text {text:button.text;font:button.font;color:button.accent?"#102521":"#edf2f5";horizontalAlignment:Text.AlignHCenter;verticalAlignment:Text.AlignVCenter;opacity:button.enabled?1:0.4}
        background:Rectangle {radius:12;color:button.down?"#63bfa7":button.accent?"#a3e4ca":"#283744"}
    }
    Text {x:32;y:24;text:"Settings · LED light";color:"#f3ddb1";font.pixelSize:30;font.bold:true}
    Action {x:1008;y:16;width:240;height:60;text:"Back to Radio";onClicked:panel.opened=false}
    Action {objectName:"ledOff";x:32;y:112;width:376;height:72;text:"Off";accent:panel.light!==null && panel.light.mode==="off";onClicked:if(panel.light)panel.light.off()}
    Action {x:432;y:112;width:376;height:72;text:"Steady colour";accent:panel.selectedMode==="steady";onClicked:panel.selectedMode="steady"}
    Action {x:832;y:112;width:416;height:72;text:"Music reactive";accent:panel.selectedMode==="music";onClicked:panel.selectedMode="music"}
    Text {x:32;y:218;text:"Brightness cap: "+Math.round(brightness.value*100)+"%";color:"#edf2f5";font.pixelSize:24}
    Slider {id:brightness;objectName:"ledBrightness";x:32;y:258;width:1216;height:56;from:0;to:1;stepSize:0.05;value:0.35}
    Text {x:32;y:340;text:panel.selectedMode==="music"?"Music sensitivity: "+sensitivity.value.toFixed(1):"Choose a steady colour";color:"#edf2f5";font.pixelSize:24}
    Slider {id:sensitivity;x:32;y:380;width:1216;height:56;from:1;to:24;stepSize:0.5;value:6;visible:panel.selectedMode==="music"}
    Row {
        x:32;y:390;spacing:24;visible:panel.selectedMode==="steady"
        Repeater {
            model:["#ff0000","#ff8000","#00ff80","#00ffff","#0000ff","#ff00ff","#ffffff"]
            delegate:Rectangle {
                required property string modelData
                width:136;height:70;radius:12;color:modelData
                border.width:panel.selectedColour===modelData?5:1
                border.color:panel.selectedColour===modelData?"#f3ddb1":"#405562"
                MouseArea {anchors.fill:parent;onClicked:panel.selectedColour=modelData}
            }
        }
    }
    Text {x:32;y:486;width:1216;height:70;text:panel.light?panel.light.message:"LED controls unavailable";textFormat:Text.PlainText;wrapMode:Text.WordWrap;color:"#a3e4ca";font.pixelSize:23}
    Text {x:32;y:568;width:780;height:100;text:"Apply starts the selected effect. Off stops it immediately. Standby and GUI exit also stop the light.";wrapMode:Text.WordWrap;color:"#aabcc9";font.pixelSize:21}
    Action {objectName:"ledApply";x:880;y:600;width:368;height:80;text:"Apply";accent:true;enabled:panel.light!==null && !panel.light.busy;onClicked:panel.light.apply(panel.selectedMode,brightness.value,sensitivity.value,panel.selectedColour)}
}
