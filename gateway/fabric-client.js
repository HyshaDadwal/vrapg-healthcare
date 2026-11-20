'use strict';

const fs = require('fs');
const path = require('path');
const crypto = require('crypto');
const grpc = require('@grpc/grpc-js');
const { connect, signers } = require('@hyperledger/fabric-gateway');

const NETWORK_ROOT = path.resolve(
    process.env.FABRIC_NETWORK_ROOT ||
    path.resolve(__dirname, '../../fabric-samples/test-network')
);

const ADMIN_MSP = path.resolve(
    process.env.FABRIC_ADMIN_MSP ||
    path.join(
        NETWORK_ROOT,
        'organizations/peerOrganizations/org1.example.com/users/Admin@org1.example.com/msp'
    )
);

const PEER_ENDPOINT =
    process.env.FABRIC_PEER_ENDPOINT || 'localhost:7051';

const PEER_HOST_ALIAS =
    process.env.FABRIC_PEER_HOST_ALIAS || 'peer0.org1.example.com';

const CONFIG = {
    mspId: 'Org1MSP',
    peerEndpoint: PEER_ENDPOINT,
    peerHostAlias: PEER_HOST_ALIAS,
    channelName: 'healthcare',
    chaincodeName: 'healthcare'
};

function parseResult(result) {
    if (!result || result.length === 0) {
        return null;
    }

    const value = Buffer.from(result).toString('utf8');

    try {
        return JSON.parse(value);
    } catch {
        return value;
    }
}

function connectToFabric() {
    const certificatePath = path.join(
        ADMIN_MSP,
        'signcerts/cert.pem'
    );

    const keyDirectory = path.join(ADMIN_MSP, 'keystore');

    const tlsCertificatePath = path.resolve(
        process.env.FABRIC_TLS_CERT_PATH ||
        path.join(
            NETWORK_ROOT,
            'organizations/peerOrganizations/org1.example.com/peers/peer0.org1.example.com/tls/ca.crt'
        )
    );

    const privateKeyFile = fs.readdirSync(keyDirectory).find(
        file => file.endsWith('_sk')
    );

    if (!privateKeyFile) {
        throw new Error('Fabric administrator private key not found.');
    }

    const identityCredentials = fs.readFileSync(certificatePath);

    const privateKey = crypto.createPrivateKey(
        fs.readFileSync(path.join(keyDirectory, privateKeyFile))
    );

    const tlsCertificate = fs.readFileSync(tlsCertificatePath);

    const client = new grpc.Client(
        CONFIG.peerEndpoint,
        grpc.credentials.createSsl(tlsCertificate),
        {
            'grpc.ssl_target_name_override': CONFIG.peerHostAlias
        }
    );

    const gateway = connect({
        client,
        identity: {
            mspId: CONFIG.mspId,
            credentials: identityCredentials
        },
        signer: signers.newPrivateKeySigner(privateKey)
    });

    const network = gateway.getNetwork(CONFIG.channelName);
    const contract = network.getContract(CONFIG.chaincodeName);

    return { client, gateway, contract };
}

async function executeTransaction(method, args, submit = false) {
    const connection = connectToFabric();

    try {
        const stringArgs = args.map(value => String(value));

        const result = submit
            ? await connection.contract.submitTransaction(
                method,
                ...stringArgs
            )
            : await connection.contract.evaluateTransaction(
                method,
                ...stringArgs
            );

        return parseResult(result);
    } finally {
        connection.gateway.close();
        connection.client.close();
    }
}

async function getPatient(patientId) {
    return executeTransaction('GetPatient', [patientId]);
}

async function registerPatient(patientId) {
    return executeTransaction(
        'RegisterPatient',
        [
            patientId,
            'Synthetic Research Patient',
            '1900-01-01',
            'Not specified'
        ],
        true
    );
}

async function recordHealthcareData(
    recordId,
    patientId,
    recordHash,
    recordType
) {
    return executeTransaction(
        'RecordHealthcareData',
        [recordId, patientId, recordHash, recordType],
        true
    );
}

async function getHealthcareRecord(recordId) {
    return executeTransaction(
        'GetHealthcareRecord',
        [recordId]
    );
}

async function verifyRecord(recordId, suppliedHash) {
    return executeTransaction(
        'VerifyRecord',
        [recordId, suppliedHash]
    );
}

module.exports = {
    getPatient,
    registerPatient,
    recordHealthcareData,
    getHealthcareRecord,
    verifyRecord
};
