-- MySQL dump 10.13  Distrib 8.0.43, for Linux (x86_64)
--
-- Host: 127.0.0.1    Database: cloud
-- ------------------------------------------------------
-- Server version	8.0.43-0ubuntu0.22.04.2

/*!40101 SET @OLD_CHARACTER_SET_CLIENT=@@CHARACTER_SET_CLIENT */;
/*!40101 SET @OLD_CHARACTER_SET_RESULTS=@@CHARACTER_SET_RESULTS */;
/*!40101 SET @OLD_COLLATION_CONNECTION=@@COLLATION_CONNECTION */;
/*!50503 SET NAMES utf8mb4 */;
/*!40103 SET @OLD_TIME_ZONE=@@TIME_ZONE */;
/*!40103 SET TIME_ZONE='+00:00' */;
/*!40014 SET @OLD_UNIQUE_CHECKS=@@UNIQUE_CHECKS, UNIQUE_CHECKS=0 */;
/*!40014 SET @OLD_FOREIGN_KEY_CHECKS=@@FOREIGN_KEY_CHECKS, FOREIGN_KEY_CHECKS=0 */;
/*!40101 SET @OLD_SQL_MODE=@@SQL_MODE, SQL_MODE='NO_AUTO_VALUE_ON_ZERO' */;
/*!40111 SET @OLD_SQL_NOTES=@@SQL_NOTES, SQL_NOTES=0 */;

--
-- Table structure for table `machine_room`
--

DROP TABLE IF EXISTS `machine_room`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `machine_room` (
  `id` int NOT NULL AUTO_INCREMENT COMMENT '主键，自增ID',
  `room_name` varchar(100) NOT NULL COMMENT '机房名称',
  `power` decimal(10,2) NOT NULL COMMENT '功率',
  `backup_power_duration` int NOT NULL COMMENT '备用电源持续时间',
  `room_longitude` decimal(10,6) NOT NULL COMMENT '机房经度',
  `room_latitude` decimal(10,6) NOT NULL COMMENT '机房纬度',
  `maintenance_unit` varchar(100) NOT NULL COMMENT '维护单位',
  `station_name` varchar(100) DEFAULT NULL COMMENT '站点名称',
  `station_longitude` decimal(10,6) DEFAULT NULL COMMENT '站点经度',
  `station_latitude` decimal(10,6) DEFAULT NULL COMMENT '站点纬度',
  `district` varchar(50) NOT NULL COMMENT '区',
  `city` varchar(50) NOT NULL COMMENT '城市',
  `room_level` varchar(50) DEFAULT NULL COMMENT '机房级别',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB AUTO_INCREMENT=9651 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Table structure for table `oil_generator`
--

DROP TABLE IF EXISTS `oil_generator`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `oil_generator` (
  `id` int NOT NULL AUTO_INCREMENT COMMENT '主键，自增ID',
  `generator_name` varchar(100) NOT NULL COMMENT '发电机名称',
  `generator_power` decimal(10,2) NOT NULL COMMENT '发电机功率',
  `district` varchar(50) NOT NULL COMMENT '区',
  `city` varchar(50) NOT NULL COMMENT '城市',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB AUTO_INCREMENT=1895 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;
/*!40103 SET TIME_ZONE=@OLD_TIME_ZONE */;

/*!40101 SET SQL_MODE=@OLD_SQL_MODE */;
/*!40014 SET FOREIGN_KEY_CHECKS=@OLD_FOREIGN_KEY_CHECKS */;
/*!40014 SET UNIQUE_CHECKS=@OLD_UNIQUE_CHECKS */;
/*!40101 SET CHARACTER_SET_CLIENT=@OLD_CHARACTER_SET_CLIENT */;
/*!40101 SET CHARACTER_SET_RESULTS=@OLD_CHARACTER_SET_RESULTS */;
/*!40101 SET COLLATION_CONNECTION=@OLD_COLLATION_CONNECTION */;
/*!40111 SET SQL_NOTES=@OLD_SQL_NOTES */;

-- Dump completed on 2025-11-13 11:41:18
