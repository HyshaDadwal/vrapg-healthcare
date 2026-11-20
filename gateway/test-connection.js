'use strict';

const fs = require('fs');
const path = require('path');
const crypto = require('crypto');
const dotenv = require('dotenv');

const ENV_FILE = process.env.GATEWAY_ENV_FILE ||
    path.resolve(__dirname, '../.env');

dotenv.config({ path: ENV_FILE });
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

const CERT_PATH = path.join(ADMIN_MSP, 'signcerts/cert.pem');
const KEY_DIR = path.join(ADMIN_MSP, 'keystore');

const TLS_CERT_PATH = path.resolve(
    process.env.FABRIC_TLS_CERT_PATH ||
    path.join(
        NETWORK_ROOT,
        'organizations/peerOrganizations/org1.example.com/peers/peer0.org1.example.com/tls/ca.crt'
    )
);

const PEER_ENDPOINT =
    process.env.FABRIC_PEER_ENDPOINT || 'localhost:7051';

const PEER_HOST_ALIAS =
    process.env.FABRIC_PEER_HOST_ALIAS || 'peer0.org1.example.com';

const MSP_ID = process.env.FABRIC_MSP_ID || 'Org1MSP';
const CHANNEL_NAME = process.env.FABRIC_CHANNEL_NAME || 'healthcare';
const CHAINCODE_NAME = process.env.FABRIC_CHAINCODE_NAME || 'healthcare';

async function main() {
    const privateKeyFile = fs.readdirSync(KEY_DIR).find(
        file => file.endsWith('_sk')
    );

    if (!privateKeyFile) {
        throw new Error('Org1 administrator private key not found.');
    }

    const credentials = fs.readFileSync(CERT_PATH);
    const privateKey = crypto.createPrivateKey(
        fs.readFileSync(path.join(KEY_DIR, privateKeyFile))
    );
    const tlsCertificate = fs.readFileSync(TLS_CERT_PATH);

    const client = new grpc.Client(
        PEER_ENDPOINT,
        grpc.credentials.createSsl(tlsCertificate),
        {
            'grpc.ssl_target_name_override': PEER_HOST_ALIAS
        }
    );

    let gateway;

    try {
        gateway = connect({
            client,
            identity: {
                mspId: MSP_ID,
                credentials
            },
            signer: signers.newPrivateKeySigner(privateKey)
        });

        console.log('Gateway connection established.');

        const network = gateway.getNetwork(CHANNEL_NAME);
        const contract = network.getContract(CHAINCODE_NAME);

        console.log('Channel and chaincode selected.');

        const result = await contract.evaluateTransaction(
            'GetPatient',
            'AUTH-ADMIN-001'
        );

        console.log('===== FABRIC QUERY RESULT =====');
        console.log(Buffer.from(result).toString('utf8'));
        console.log('===== CONNECTION TEST PASSED =====');
    } finally {
        if (gateway) {
            gateway.close();
        }
        client.close();
    }
}

main().catch(error => {
    console.error('===== CONNECTION TEST FAILED =====');
    console.error(error.message);
    process.exitCode = 1;
});
