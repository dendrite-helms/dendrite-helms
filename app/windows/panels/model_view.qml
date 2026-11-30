// SPDX-License-Identifier: AGPL-3.0-or-later
import QtQuick
import QtQuick3D
import QtQuick3D.Helpers
import Dendrite.Models 1.0

Rectangle {
    color: "#F4F5F7"
    View3D {
        id: view
        anchors.fill: parent
        environment: SceneEnvironment {
            clearColor: "#F4F5F7"
            backgroundMode: SceneEnvironment.Color
            antialiasingMode: SceneEnvironment.MSAA
            antialiasingQuality: SceneEnvironment.High
        }
        Node {
            id: origin
            objectName: "origin"
            PerspectiveCamera {
                id: camera
                objectName: "camera"
                position: Qt.vector3d(0, 0, 100)
                fieldOfView: 30
                clipNear: 0.1
                clipFar: 100000
                DirectionalLight { eulerRotation.x: -20; eulerRotation.y: -20; brightness: 1.0 }
            }
        }
        DirectionalLight { eulerRotation.x: 60; eulerRotation.y: 140; brightness: 0.35 }
        Model {
            geometry: ModelGeometry { objectName: "geometry" }
            materials: PrincipledMaterial {
                baseColor: "#8E99A6"
                roughness: 0.55
                metalness: 0.0
                cullMode: Material.NoCulling
            }
        }
        OrbitCameraController {
            origin: origin
            camera: camera
        }
    }
}
