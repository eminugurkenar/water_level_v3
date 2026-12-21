// Zigbee2MQTT external converter for the water level sensor in water_level_v2.ino.
// Copy it into Zigbee2MQTT's data/external_converters folder and restart.

const exposes = require('zigbee-herdsman-converters/lib/exposes');
const e = exposes.presets;
const ea = exposes.access;

// Distance from the sensor to the bottom of the tank, in mm.
const TANK_HEIGHT_MM = 2000;

const definition = {
    zigbeeModel: ['DistanceSensor'],
    model: 'DistanceSensor',
    vendor: 'Custom',
    description: 'ESP32 Distance Sensor (Water Level)',
    fromZigbee: [{
        cluster: 'genAnalogInput',
        type: ['attributeReport', 'readResponse'],
        convert: (model, msg, publish, options, meta) => {
            if (msg.data.presentValue === undefined) return;
            // The firmware reports the distance in cm with 0.1 cm resolution.
            const distance = Math.round(msg.data.presentValue * 10);
            return {
                distance,
                water_level: TANK_HEIGHT_MM - distance,
            };
        },
    }],
    toZigbee: [],
    // The firmware sends its reports to whatever is in its binding table, so
    // without this binding they never reach Zigbee2MQTT. Only bind: reporting
    // is left unconfigured because the firmware sends its own reports and
    // disables automatic ones.
    configure: async (device, coordinatorEndpoint) => {
        const endpoint = device.getEndpoint(9);  // ZIGBEE_WATER_LEVEL_ENDPOINT
        await endpoint.bind('genAnalogInput', coordinatorEndpoint);
    },
    // Read-only: the device sleeps almost all the time, so a GET would fail.
    exposes: [
        e.numeric('distance', ea.STATE).withUnit('mm')
            .withDescription('Measured distance from the sensor to the water'),
        e.numeric('water_level', ea.STATE).withUnit('mm')
            .withDescription('Water level above the tank bottom'),
    ],
};

module.exports = definition;
