'use strict';

const http = require('http');
const crypto = require('crypto');
const path = require('path');
const dotenv = require('dotenv');

const ENV_FILE = process.env.GATEWAY_ENV_FILE;

if (ENV_FILE) {
    dotenv.config({ path: path.resolve(ENV_FILE) });
} else {
    dotenv.config();
}

process.env.GATEWAY_SHARED_TOKEN =
    process.env.FABRIC_GATEWAY_TOKEN || '';

const fabric = require('./fabric-client');

const HOST = process.env.GATEWAY_HOST || '127.0.0.1';
const PORT = Number(process.env.GATEWAY_PORT || 7070);
const MAX_BODY_SIZE = 64 * 1024;

function sendJson(response, status, data) {
    response.writeHead(status, {
        'Content-Type': 'application/json',
        'Cache-Control': 'no-store'
    });
    response.end(JSON.stringify(data));
}

function authorized(request) {
    const expected = process.env.GATEWAY_SHARED_TOKEN || '';
    const supplied = request.headers.authorization || '';

    if (!expected || !supplied.startsWith('Bearer ')) {
        return false;
    }

    const actual = supplied.slice(7);

    if (actual.length !== expected.length) {
        return false;
    }

    return crypto.timingSafeEqual(
        Buffer.from(actual),
        Buffer.from(expected)
    );
}

function readBody(request) {
    return new Promise((resolve, reject) => {
        let body = '';
        let size = 0;

        request.on('data', chunk => {
            size += chunk.length;

            if (size > MAX_BODY_SIZE) {
                reject(new Error('Request body too large'));
                request.destroy();
                return;
            }

            body += chunk.toString('utf8');
        });

        request.on('end', () => {
            try {
                resolve(JSON.parse(body || '{}'));
            } catch {
                reject(new Error('Invalid JSON request body'));
            }
        });

        request.on('error', reject);
    });
}

function validText(value, maxLength = 128) {
    return typeof value === 'string'
        && value.length > 0
        && value.length <= maxLength
        && value.trim() === value;
}

function isMissingLedgerEntry(error) {
    return /does not exist|not found/i.test(error.message || '');
}

async function registerPatient(patientId) {
    try {
        const existing = await fabric.getPatient(patientId);

        return {
            alreadyRegistered: true,
            patient: existing
        };
    } catch (error) {
        if (!isMissingLedgerEntry(error)) {
            throw error;
        }
    }

    const result = await fabric.registerPatient(patientId);

    return {
        alreadyRegistered: false,
        patient: result
    };
}

async function anchorRecord(data) {
    const { recordId, patientId, recordHash, recordType } = data;

    if (
        !validText(recordId) ||
        !validText(patientId, 64) ||
        !validText(recordType, 100) ||
        typeof recordHash !== 'string' ||
        !/^[a-f0-9]{64}$/i.test(recordHash)
    ) {
        throw Object.assign(
            new Error('Invalid record anchoring fields'),
            { status: 400 }
        );
    }

    let existing;

    try {
        existing = await fabric.getHealthcareRecord(recordId);
    } catch (error) {
        if (!isMissingLedgerEntry(error)) {
            throw error;
        }
    }

    if (existing) {
        const matches =
            existing.patientId === patientId &&
            existing.recordHash === recordHash &&
            existing.recordType === recordType;

        if (!matches) {
            throw Object.assign(
                new Error('Record ID already exists with different data'),
                { status: 409 }
            );
        }

        const verification = await fabric.verifyRecord(
            recordId,
            recordHash
        );

        if (!verification.valid) {
            throw new Error('Existing ledger record failed hash verification');
        }

        return {
            status: 'anchored',
            alreadyAnchored: true,
            record: existing,
            verification
        };
    }

    await fabric.recordHealthcareData(
        recordId,
        patientId,
        recordHash,
        recordType
    );

    const record = await fabric.getHealthcareRecord(recordId);

    if (
        record.patientId !== patientId ||
        record.recordHash !== recordHash ||
        record.recordType !== recordType
    ) {
        throw new Error('Ledger record does not match submitted data');
    }

    const verification = await fabric.verifyRecord(
        recordId,
        recordHash
    );

    if (!verification.valid) {
        throw new Error('Newly anchored record failed hash verification');
    }

    return {
        status: 'anchored',
        alreadyAnchored: false,
        record,
        verification
    };
}

const server = http.createServer(async (request, response) => {
    if (!authorized(request)) {
        return sendJson(response, 401, {
            error: 'Unauthorized Gateway request'
        });
    }

    try {
        const url = new URL(request.url, `http://${HOST}:${PORT}`);

        if (request.method === 'GET' && url.pathname === '/health') {
            return sendJson(response, 200, {
                status: 'success',
                service: 'Fabric Gateway'
            });
        }

        if (
            request.method === 'POST' &&
            url.pathname === '/patients/register'
        ) {
            const data = await readBody(request);

            if (!validText(data.patientId, 64)) {
                return sendJson(response, 400, {
                    error: 'Invalid patient identifier'
                });
            }

            const result = await registerPatient(data.patientId);
            return sendJson(response, 200, result);
        }

        if (
            request.method === 'POST' &&
            url.pathname === '/records/anchor'
        ) {
            const data = await readBody(request);
            const result = await anchorRecord(data);

            return sendJson(response, 200, result);
        }

        if (
            request.method === 'POST' &&
            url.pathname === '/records/verify'
        ) {
            const data = await readBody(request);

            if (
                !validText(data.recordId) ||
                typeof data.recordHash !== 'string' ||
                !/^[a-f0-9]{64}$/i.test(data.recordHash)
            ) {
                return sendJson(response, 400, {
                    error: 'Invalid verification fields'
                });
            }

            const result = await fabric.verifyRecord(
                data.recordId,
                data.recordHash
            );

            return sendJson(response, 200, result);
        }

        const recordMatch = url.pathname.match(
            /^\/records\/([A-Za-z0-9_-]{1,128})$/
        );

        if (request.method === 'GET' && recordMatch) {
            const record = await fabric.getHealthcareRecord(
                recordMatch[1]
            );

            return sendJson(response, 200, record);
        }

        return sendJson(response, 404, {
            error: 'Gateway endpoint not found'
        });

    } catch (error) {
        console.error('Gateway request failed:', error.message);

        const status = error.status || 502;
        const message = error.status
            ? error.message
            : 'Fabric Gateway request failed';

        return sendJson(response, status, { error: message });
    }
});

if (!process.env.GATEWAY_SHARED_TOKEN) {
    console.error('GATEWAY_SHARED_TOKEN is not configured.');
    process.exit(1);
}

server.listen(PORT, HOST, () => {
    console.log(`Fabric Gateway service listening on ${HOST}:${PORT}`);
});
