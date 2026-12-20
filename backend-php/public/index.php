<?php

declare(strict_types=1);

use App\App;
use App\Config;
use App\Database;
use App\Http\Request;
use App\Ml\HttpMlClient;

require dirname(__DIR__) . '/vendor/autoload.php';

$config = Config::fromEnv();
$app = new App(
    $config,
    Database::connect($config->dbPath),
    new HttpMlClient($config->mlServiceUrl, $config->mlTimeoutSeconds),
);
$app->handle(Request::fromGlobals())->send();
